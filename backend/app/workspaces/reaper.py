import asyncio
import os
from functools import lru_cache
from pathlib import Path

from app.db.connection import asyncSessionlocal
from app.sandbox.docker_runtime import DockerSandboxRuntime
from app.workspaces.orchestrator import WorkspaceOrchestrator
from app.workspaces.templates import TemplateRegistry


@lru_cache
def get_orchestrator() -> WorkspaceOrchestrator:
    base_dir = Path(
        os.getenv("SKILLPROOF_WORKSPACES_DIR", "/tmp/skillproof_workspaces")
    )
    max_concurrent = int(os.getenv("SKILLPROOF_MAX_CONCURRENT_WORKSPACES", "4"))
    idle_ttl = int(os.getenv("SKILLPROOF_WORKSPACE_IDLE_TTL_MINUTES", "30"))
    oci_runtime = os.getenv("SKILLPROOF_OCI_RUNTIME") or None

    return WorkspaceOrchestrator(
        runtime=DockerSandboxRuntime(),
        templates=TemplateRegistry(),
        base_workspace_dir=base_dir,
        max_concurrent_workspaces=max_concurrent,
        idle_ttl_minutes=idle_ttl,
        oci_runtime=oci_runtime,
    )


async def run_workspace_reaper(interval_seconds: int = 60) -> None:
    """Periodically expire and destroy idle workspaces."""
    orchestrator = get_orchestrator()
    while True:
        try:
            async with asyncSessionlocal() as db:
                expired = await orchestrator.expire_stale_workspaces(db)
                if expired:
                    print(f"Workspace reaper expired {expired} stale workspace(s)")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"Workspace reaper error: {exc}")

        await asyncio.sleep(interval_seconds)
