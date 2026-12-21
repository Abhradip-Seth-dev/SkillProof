import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Challenge, Workspace, WorkspaceStatus
from app.sandbox.runtime import (
    SandboxHandle,
    SandboxRuntime,
    SandboxSpec,
    SecurityPolicy,
)
from app.workspaces.templates import TemplateRegistry

ACTIVE_STATUSES = (
    WorkspaceStatus.PROVISIONING,
    WorkspaceStatus.READY,
    WorkspaceStatus.ACTIVE,
    WorkspaceStatus.SNAPSHOTTING,
)


class WorkspaceCapacityError(RuntimeError):
    """Raised when global concurrent workspace capacity is reached."""


class WorkspaceConflictError(RuntimeError):
    """Raised when a user already has an active workspace on another challenge."""


class WorkspaceNotFoundError(KeyError):
    """Raised when workspace does not exist or is not owned by the caller."""


class WorkspaceOrchestrator:
    """Manages sandboxed workspace provisioning, concurrency caps, and cleanup."""

    def __init__(
        self,
        runtime: SandboxRuntime,
        templates: TemplateRegistry,
        base_workspace_dir: Path,
        max_concurrent_workspaces: int = 4,
        idle_ttl_minutes: int = 30,
        oci_runtime: str | None = None,
    ) -> None:
        self._runtime = runtime
        self._templates = templates
        self._base_dir = base_workspace_dir.resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._max_concurrent = max_concurrent_workspaces
        self._idle_ttl = timedelta(minutes=idle_ttl_minutes)
        self._oci_runtime = oci_runtime

    async def provision_workspace(
        self,
        db: AsyncSession,
        user_id: uuid.UUID,
        challenge: Challenge,
        template_id: str = "python-fastapi",
    ) -> Workspace:
        existing = await db.scalar(
            select(Workspace).where(
                Workspace.user_id == user_id,
                Workspace.status.in_(ACTIVE_STATUSES),
            )
        )
        if existing is not None:
            if existing.challenge_id == challenge.id:
                return existing
            raise WorkspaceConflictError(
                f"Active workspace {existing.id} already exists for another challenge"
            )

        active_count = (
            await db.scalar(
                select(func.count())
                .select_from(Workspace)
                .where(Workspace.status.in_(ACTIVE_STATUSES))
            )
        ) or 0
        if active_count >= self._max_concurrent:
            raise WorkspaceCapacityError(
                f"Global workspace limit ({self._max_concurrent}) reached"
            )

        template = self._templates.get(template_id)
        workspace_id = uuid.uuid4()
        ws_dir = (self._base_dir / str(workspace_id)).resolve()
        if not ws_dir.is_relative_to(self._base_dir):
            raise ValueError("Invalid workspace path")

        now = datetime.now(timezone.utc)
        workspace = Workspace(
            id=workspace_id,
            user_id=user_id,
            challenge_id=challenge.id,
            template_id=template.id,
            host_workspace_path=str(ws_dir),
            status=WorkspaceStatus.PROVISIONING,
            cpu_limit=template.default_cpus,
            memory_limit_mb=template.default_memory_mb,
            pids_limit=template.default_pids_limit,
            last_activity_at=now,
            expires_at=now + self._idle_ttl,
        )
        db.add(workspace)
        await db.commit()
        await db.refresh(workspace)

        try:
            self._write_starter_files(ws_dir, template.starter_files)
            try:
                ws_dir.chmod(0o777)
            except OSError:
                pass
            policy = SecurityPolicy(
                cpus=template.default_cpus,
                memory_mb=template.default_memory_mb,
                pids_limit=template.default_pids_limit,
                network_mode="bridge" if template.network_enabled else "none",
                oci_runtime=self._oci_runtime,
            )
            handle = await self._runtime.provision(
                SandboxSpec(
                    workspace_id=str(workspace_id),
                    image=template.base_image,
                    host_workspace_dir=ws_dir,
                    container_workdir=template.workdir,
                    policy=policy,
                    env={
                        "HOME": "/workspace",
                        "TERM": "xterm-256color",
                        "XDG_CACHE_HOME": "/workspace/.cache",
                        "PIP_CACHE_DIR": "/workspace/.cache/pip",
                        "PYTHONUSERBASE": "/workspace/.local",
                        "npm_config_cache": "/workspace/.cache/npm",
                        "npm_config_prefix": "/workspace/.local",
                        "PNPM_HOME": "/workspace/.local/share/pnpm",
                        "npm_config_store_dir": "/workspace/.cache/pnpm-store",
                        "BUN_INSTALL": "/workspace/.bun",
                        "PATH": "/workspace/.local/bin:/workspace/.local/share/pnpm:/workspace/.bun/bin:/usr/local/bin:/usr/bin:/bin",
                    },
                )
            )
            workspace.runtime_id = handle.sandbox_id
            workspace.status = WorkspaceStatus.READY
            await db.commit()
            await db.refresh(workspace)
            return workspace
        except Exception:
            workspace.status = WorkspaceStatus.FAILED
            workspace.destroyed_at = datetime.now(timezone.utc)
            await db.commit()
            shutil.rmtree(ws_dir, ignore_errors=True)
            raise

    async def destroy_workspace(
        self,
        db: AsyncSession,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Workspace:
        workspace = await db.scalar(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.user_id == user_id,
            )
        )
        if workspace is None:
            raise WorkspaceNotFoundError(f"Workspace not found: {workspace_id}")

        await self._teardown_runtime_and_files(workspace)
        workspace.status = WorkspaceStatus.DESTROYED
        workspace.destroyed_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(workspace)
        return workspace

    async def expire_stale_workspaces(self, db: AsyncSession) -> int:
        now = datetime.now(timezone.utc)
        stale = (
            await db.scalars(
                select(Workspace).where(
                    Workspace.status.in_(ACTIVE_STATUSES),
                    Workspace.expires_at <= now,
                )
            )
        ).all()

        for ws in stale:
            await self._teardown_runtime_and_files(ws)
            ws.status = WorkspaceStatus.EXPIRED
            ws.destroyed_at = now

        if stale:
            await db.commit()
        return len(stale)

    async def _teardown_runtime_and_files(self, workspace: Workspace) -> None:
        if workspace.runtime_id:
            await self._runtime.destroy(
                SandboxHandle(
                    sandbox_id=workspace.runtime_id,
                    workspace_id=str(workspace.id),
                    runtime_name="docker-oci",
                )
            )
        shutil.rmtree(workspace.host_workspace_path, ignore_errors=True)

    @staticmethod
    def _write_starter_files(ws_dir: Path, files: dict[str, str]) -> None:
        ws_dir.mkdir(parents=True, exist_ok=True)
        for rel_path, content in files.items():
            target = (ws_dir / rel_path).resolve()
            if not target.is_relative_to(ws_dir):
                raise ValueError(f"Unsafe starter file path: {rel_path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
