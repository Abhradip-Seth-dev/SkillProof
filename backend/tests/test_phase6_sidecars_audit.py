import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    Difficulty,
    ExecutionAudit,
    TestCase,
    user as User,
)
from app.routers.workspaces import get_orchestrator
from app.sandbox.docker_runtime import DockerSandboxRuntime
from app.sandbox.runtime import SandboxSpec, SecurityPolicy
from app.sandbox.sidecars import (
    SUPPORTED_SIDECARS,
    SidecarGroup,
    build_sidecar_run_args,
)
from app.services.auth.clerk import require_auth
from app.services.evaluation_service.evaluation_service import process_submission
from app.workspaces.orchestrator import WorkspaceOrchestrator
from app.workspaces.templates import TemplateRegistry
from main import app
from tests.test_phase1_sandbox import FakeRuntime


@pytest_asyncio.fixture
async def db_session():
    async with asyncSessionlocal() as session:
        yield session
    await async_engine.dispose()


def _auth_as(clerk_user_id: str):
    app.dependency_overrides[require_auth] = lambda: SimpleNamespace(
        is_signed_in=True,
        payload={"sub": clerk_user_id},
    )


def test_sidecar_run_args_have_hardening_and_no_host_ports():
    args = build_sidecar_run_args(
        "eval-1", "sp-net-eval-1", SUPPORTED_SIDECARS["redis"]
    )
    assert "-p" not in args and "--publish" not in args
    assert "--cap-drop" in args and args[args.index("--cap-drop") + 1] == "ALL"
    assert "--pids-limit" in args and args[args.index("--pids-limit") + 1] == "64"
    assert "--network" in args and args[args.index("--network") + 1] == "sp-net-eval-1"


@pytest.mark.asyncio
async def test_real_docker_internal_network_and_redis_sidecar(tmp_path: Path):
    eval_id = f"p6-{uuid.uuid4().hex[:8]}"
    group = SidecarGroup(eval_id=eval_id)
    runtime = DockerSandboxRuntime()
    ws_dir = tmp_path / eval_id
    ws_dir.mkdir(parents=True, exist_ok=True)

    handle = None
    try:
        env = await group.start(["redis"])
        assert env["REDIS_URL"] == "redis://redis:6379/0"

        spec = SandboxSpec(
            workspace_id=eval_id,
            image="postgres:17-alpine",
            host_workspace_dir=ws_dir,
            policy=SecurityPolicy(
                uid=10001,
                gid=10001,
                read_only_rootfs=True,
                network_mode=group.network_name,
                pids_limit=32,
                memory_mb=128,
            ),
            env=env,
        )
        handle = await runtime.provision(spec)
        # Verify eval container resolves 'redis' on internal network and receives REDIS_URL
        res = await runtime.exec_command(
            handle,
            ["/bin/sh", "-c", "echo $REDIS_URL && getent hosts redis"],
        )
        assert res.exit_code == 0
        assert "redis://redis:6379/0" in res.stdout
        assert "redis" in res.stdout
    finally:
        if handle is not None:
            await runtime.destroy(handle)
        await group.teardown()


@pytest.mark.asyncio
async def test_execution_audit_records_full_lifecycle(
    db_session, tmp_path: Path, monkeypatch
):
    suffix = uuid.uuid4().hex[:8]
    monkeypatch.setenv("SKILLPROOF_SNAPSHOTS_DIR", str(tmp_path / "snapshots"))

    dev = User(clerk_user_id=f"p6_dev_{suffix}", email=f"p6_{suffix}@example.com")
    db_session.add(dev)
    await db_session.flush()

    challenge = Challenge(
        title=f"Audit Test {suffix}",
        slug=f"audit-{suffix}",
        description="d",
        difficulty=Difficulty.EASY,
        created_by=dev.id,
        is_published=True,
    )
    db_session.add(challenge)
    await db_session.flush()

    tc = TestCase(
        challenge_id=challenge.id,
        input_data="1",
        expected_output="1",
        is_hidden=False,
        points=10,
        sequence=1,
    )
    db_session.add(tc)
    await db_session.commit()

    orchestrator = WorkspaceOrchestrator(
        runtime=FakeRuntime(),
        templates=TemplateRegistry(),
        base_workspace_dir=tmp_path / "workspaces",
        max_concurrent_workspaces=4,
    )
    app.dependency_overrides[get_orchestrator] = lambda: orchestrator
    _auth_as(dev.clerk_user_id)

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            ws_res = await client.post(
                "/api/v1/workspaces/",
                json={"challenge_id": str(challenge.id)},
            )
            assert ws_res.status_code == 201
            ws_id = ws_res.json()["id"]

            sub_res = await client.post(f"/api/v1/workspaces/{ws_id}/submit")
            assert sub_res.status_code == 202
            sub_id = uuid.UUID(sub_res.json()["id"])

            await process_submission(
                db=db_session,
                submission_id=sub_id,
                runtime=FakeRuntime(),
            )

            del_res = await client.delete(f"/api/v1/workspaces/{ws_id}")
            assert del_res.status_code == 204

        audits = (
            await db_session.scalars(
                select(ExecutionAudit)
                .where(ExecutionAudit.user_id == dev.id)
                .order_by(ExecutionAudit.created_at.asc())
            )
        ).all()
        actions = [a.action for a in audits]
        assert actions == ["PROVISION", "SNAPSHOT", "EVALUATE", "DESTROY"]
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(challenge)
        await db_session.delete(dev)
        await db_session.commit()
