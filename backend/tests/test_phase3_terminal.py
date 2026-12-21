import asyncio
import uuid
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.routers.terminal as terminal_router
from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import Challenge, Difficulty, user as User
from app.sandbox.docker_runtime import DockerSandboxRuntime
from app.workspaces.orchestrator import WorkspaceOrchestrator
from app.workspaces.reaper import get_orchestrator
from app.workspaces.templates import TemplateRegistry, TemplateSpec
from main import app


def test_terminal_ws_rejects_unauthenticated():
    client = TestClient(app)
    ws_id = uuid.uuid4()
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/ws/workspaces/{ws_id}/terminal"):
            pass
    assert exc_info.value.code == 4401


def test_terminal_ws_real_docker_pty_and_isolation(tmp_path: Path, monkeypatch):
    suffix = uuid.uuid4().hex[:8]

    async def _seed():
        async with asyncSessionlocal() as db:
            u1 = User(clerk_user_id=f"term_u1_{suffix}", email=f"tu1_{suffix}@example.com")
            u2 = User(clerk_user_id=f"term_u2_{suffix}", email=f"tu2_{suffix}@example.com")
            db.add_all([u1, u2])
            await db.flush()

            c = Challenge(
                title=f"Terminal Test {suffix}",
                slug=f"term-{suffix}",
                description="d",
                difficulty=Difficulty.EASY,
                created_by=u1.id,
                is_published=True,
            )
            db.add(c)
            await db.commit()
            await db.refresh(u1)
            await db.refresh(u2)
            await db.refresh(c)

            registry = TemplateRegistry(
                [
                    TemplateSpec(
                        id="alpine-test",
                        name="Alpine Test",
                        base_image="postgres:17-alpine",
                        default_cpus=0.5,
                        default_memory_mb=128,
                        default_pids_limit=32,
                    )
                ]
            )
            orch = WorkspaceOrchestrator(
                runtime=DockerSandboxRuntime(),
                templates=registry,
                base_workspace_dir=tmp_path,
                max_concurrent_workspaces=4,
            )
            ws = await orch.provision_workspace(db, u1.id, c, "alpine-test")
            await async_engine.dispose()
            return u1, u2, c, ws, orch

    async def _cleanup(u1_id, u2_id, c_id, ws_id, orch):
        async with asyncSessionlocal() as db:
            try:
                await orch.destroy_workspace(db, ws_id, u1_id)
            except Exception:
                pass
            c = await db.get(Challenge, c_id)
            u1 = await db.get(User, u1_id)
            u2 = await db.get(User, u2_id)
            if c:
                await db.delete(c)
            if u1:
                await db.delete(u1)
            if u2:
                await db.delete(u2)
            await db.commit()
        await async_engine.dispose()

    u1, u2, c, ws, orch = asyncio.run(_seed())
    app.dependency_overrides[get_orchestrator] = lambda: orch

    try:
        # 1. Cross-user access must be rejected with 4404
        monkeypatch.setattr(
            terminal_router,
            "verify_ws_token",
            lambda _tok: u2.clerk_user_id,
        )
        client = TestClient(app)
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect(
                f"/ws/workspaces/{ws.id}/terminal?token=fake-u2"
            ):
                pass
        assert exc_info.value.code == 4404

        asyncio.run(async_engine.dispose())

        # 2. Owner connects and executes real commands inside hardened container PTY
        monkeypatch.setattr(
            terminal_router,
            "verify_ws_token",
            lambda _tok: u1.clerk_user_id,
        )
        with client.websocket_connect(
            f"/ws/workspaces/{ws.id}/terminal?token=fake-u1"
        ) as websocket:
            ready_frame = websocket.receive_json()
            assert ready_frame == {"type": "status", "status": "READY"}

            websocket.send_json({"type": "ping"})
            assert websocket.receive_json() == {"type": "pong"}

            websocket.send_json({"type": "resize", "cols": 100, "rows": 30})
            websocket.send_json({"type": "stdin", "data": "id -u\n"})

            collected = ""
            for _ in range(20):
                frame = websocket.receive_json()
                if frame.get("type") == "stdout":
                    collected += frame["data"]
                    if "10001" in collected:
                        break
            assert "10001" in collected

            websocket.send_json(
                {"type": "stdin", "data": "touch /evil_ws_ro || echo RO_OK\n"}
            )
            ro_output = ""
            for _ in range(20):
                frame = websocket.receive_json()
                if frame.get("type") == "stdout":
                    ro_output += frame["data"]
                    if "RO_OK" in ro_output:
                        break
            assert "RO_OK" in ro_output
    finally:
        app.dependency_overrides.clear()
        asyncio.run(async_engine.dispose())
        asyncio.run(_cleanup(u1.id, u2.id, c.id, ws.id, orch))
