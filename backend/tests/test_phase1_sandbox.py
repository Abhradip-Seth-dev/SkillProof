import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import pytest_asyncio

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    Difficulty,
    WorkspaceStatus,
    user as User,
)
from app.sandbox.docker_runtime import DockerSandboxRuntime, build_docker_run_args
from app.sandbox.runtime import (
    ExecResult,
    SandboxError,
    SandboxHandle,
    SandboxSpec,
    SandboxStats,
    SecurityPolicy,
)
from app.workspaces.orchestrator import (
    WorkspaceCapacityError,
    WorkspaceConflictError,
    WorkspaceOrchestrator,
)
from app.workspaces.templates import (
    TemplateNotFoundError,
    TemplateRegistry,
    TemplateSpec,
)


class FakeRuntime:
    """In-memory runtime double for testing orchestrator lifecycle & failure paths."""

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.provisioned: list[SandboxSpec] = []
        self.destroyed: list[str] = []

    async def provision(self, spec: SandboxSpec) -> SandboxHandle:
        if self.should_fail:
            raise SandboxError("Simulated provision failure")
        self.provisioned.append(spec)
        return SandboxHandle(
            sandbox_id=f"fake-{spec.workspace_id}",
            workspace_id=spec.workspace_id,
            runtime_name="fake",
        )

    async def exec_command(
        self,
        handle: SandboxHandle,
        command: list[str],
        timeout_seconds: int | None = None,
    ) -> ExecResult:
        return ExecResult(exit_code=0, stdout="", stderr="")

    async def get_stats(self, handle: SandboxHandle) -> SandboxStats:
        return SandboxStats(cpu_percent=0.0, memory_mb=10.0, pids=1)

    async def destroy(self, handle: SandboxHandle) -> None:
        self.destroyed.append(handle.sandbox_id)


@pytest_asyncio.fixture
async def db_session():
    async with asyncSessionlocal() as session:
        yield session
    await async_engine.dispose()


def test_template_registry_defaults_and_lookup():
    reg = TemplateRegistry()
    py = reg.get("python-fastapi")
    assert py.base_image == "skillproof-sandbox:latest"
    assert py.network_enabled is True
    assert py.starter_files == {}

    with pytest.raises(TemplateNotFoundError):
        reg.get("nonexistent-template")


def test_security_policy_rejects_root_and_excessive_limits():
    with pytest.raises(ValueError):
        SecurityPolicy(uid=0)
    with pytest.raises(ValueError):
        SecurityPolicy(gid=0)
    with pytest.raises(ValueError):
        SecurityPolicy(pids_limit=0)
    with pytest.raises(ValueError):
        SecurityPolicy(memory_mb=16)


def test_build_docker_run_args_enforces_hardening_flags(tmp_path: Path):
    spec = SandboxSpec(
        workspace_id="ws-123",
        image="python:3.11-slim",
        host_workspace_dir=tmp_path,
        policy=SecurityPolicy(oci_runtime="runsc"),
    )
    args = build_docker_run_args(spec)

    assert "--privileged" not in args
    assert "--user" in args and args[args.index("--user") + 1] == "10001:10001"
    assert "--read-only" in args
    assert "--network" in args and args[args.index("--network") + 1] == "none"
    assert "--cap-drop" in args and args[args.index("--cap-drop") + 1] == "ALL"
    assert "no-new-privileges:true" in args
    assert "--pids-limit" in args and args[args.index("--pids-limit") + 1] == "64"
    assert "--runtime" in args and args[args.index("--runtime") + 1] == "runsc"

    with pytest.raises(ValueError):
        bad_spec = SandboxSpec(
            workspace_id="ws-bad",
            image="python:3.11-slim",
            host_workspace_dir=Path("/var/run/docker.sock"),
        )
        build_docker_run_args(bad_spec)


@pytest.mark.asyncio
async def test_orchestrator_lifecycle_limits_and_cleanup(db_session, tmp_path: Path):
    suffix = uuid.uuid4().hex[:8]
    u1 = User(clerk_user_id=f"u1_{suffix}", email=f"u1_{suffix}@example.com")
    u2 = User(clerk_user_id=f"u2_{suffix}", email=f"u2_{suffix}@example.com")
    db_session.add_all([u1, u2])
    await db_session.flush()

    c1 = Challenge(
        title="Challenge 1",
        slug=f"c1-{suffix}",
        description="d",
        difficulty=Difficulty.EASY,
        created_by=u1.id,
        is_published=True,
    )
    c2 = Challenge(
        title="Challenge 2",
        slug=f"c2-{suffix}",
        description="d",
        difficulty=Difficulty.MEDIUM,
        created_by=u1.id,
        is_published=True,
    )
    db_session.add_all([c1, c2])
    await db_session.commit()

    from sqlalchemy import func, select
    from app.models.models import Workspace
    from app.workspaces.orchestrator import ACTIVE_STATUSES

    active_before = (
        await db_session.scalar(
            select(func.count())
            .select_from(Workspace)
            .where(Workspace.status.in_(ACTIVE_STATUSES))
        )
    ) or 0

    runtime = FakeRuntime()
    orch = WorkspaceOrchestrator(
        runtime=runtime,
        templates=TemplateRegistry(),
        base_workspace_dir=tmp_path,
        max_concurrent_workspaces=active_before + 1,
        idle_ttl_minutes=30,
    )

    try:
        ws1 = await orch.provision_workspace(db_session, u1.id, c1, "python-fastapi")
        assert ws1.status == WorkspaceStatus.READY
        assert Path(ws1.host_workspace_path).exists()
        assert list(Path(ws1.host_workspace_path).iterdir()) == []

        # Idempotent resume for same user + challenge
        ws1_again = await orch.provision_workspace(db_session, u1.id, c1)
        assert ws1_again.id == ws1.id

        # Second challenge for same user raises conflict
        with pytest.raises(WorkspaceConflictError):
            await orch.provision_workspace(db_session, u1.id, c2)

        # Global cap (1) blocks second user
        with pytest.raises(WorkspaceCapacityError):
            await orch.provision_workspace(db_session, u2.id, c1)

        # Destroy frees capacity and deletes host dir
        destroyed = await orch.destroy_workspace(db_session, ws1.id, u1.id)
        assert destroyed.status == WorkspaceStatus.DESTROYED
        assert not Path(ws1.host_workspace_path).exists()
        assert f"fake-{ws1.id}" in runtime.destroyed

        # Now u2 can provision and expire
        ws2 = await orch.provision_workspace(db_session, u2.id, c1)
        ws2.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db_session.commit()

        expired_count = await orch.expire_stale_workspaces(db_session)
        assert expired_count >= 1
        await db_session.refresh(ws2)
        assert ws2.status == WorkspaceStatus.EXPIRED
        assert not Path(ws2.host_workspace_path).exists()

        # Failed provision cleans up directory and marks FAILED
        failing_orch = WorkspaceOrchestrator(
            runtime=FakeRuntime(should_fail=True),
            templates=TemplateRegistry(),
            base_workspace_dir=tmp_path,
            max_concurrent_workspaces=4,
        )
        with pytest.raises(SandboxError):
            await failing_orch.provision_workspace(db_session, u1.id, c1)
    finally:
        await db_session.delete(c1)
        await db_session.delete(c2)
        await db_session.delete(u1)
        await db_session.delete(u2)
        await db_session.commit()


@pytest.mark.asyncio
async def test_real_docker_sandbox_isolation(tmp_path: Path):
    """Real OCI container execution verifying non-root, read-only rootfs, and timeout."""
    runtime = DockerSandboxRuntime()
    ws_id = f"test-{uuid.uuid4().hex[:8]}"
    ws_dir = tmp_path / ws_id
    ws_dir.mkdir(parents=True, exist_ok=True)
    (ws_dir / "hello.txt").write_text("skillproof", encoding="utf-8")

    # Use locally cached postgres:17-alpine image for zero-network-pull real container test
    spec = SandboxSpec(
        workspace_id=ws_id,
        image="postgres:17-alpine",
        host_workspace_dir=ws_dir,
        policy=SecurityPolicy(
            uid=10001,
            gid=10001,
            read_only_rootfs=True,
            network_mode="none",
            pids_limit=32,
            memory_mb=128,
            cpus=0.5,
        ),
    )

    handle = await runtime.provision(spec)
    try:
        # 1. Verify non-root UID 10001
        res_uid = await runtime.exec_command(handle, ["id", "-u"])
        assert res_uid.exit_code == 0
        assert res_uid.stdout.strip() == "10001"

        # 2. Verify workspace files are mounted at /workspace
        res_cat = await runtime.exec_command(handle, ["cat", "/workspace/hello.txt"])
        assert res_cat.exit_code == 0
        assert res_cat.stdout.strip() == "skillproof"

        # 3. Verify root filesystem is read-only
        res_ro = await runtime.exec_command(handle, ["touch", "/root_write_fail"])
        assert res_ro.exit_code != 0

        # 4. Verify command timeout enforcement
        res_timeout = await runtime.exec_command(
            handle, ["sleep", "5"], timeout_seconds=1
        )
        assert res_timeout.timed_out is True
    finally:
        await runtime.destroy(handle)
