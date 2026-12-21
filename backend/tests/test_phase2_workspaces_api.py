import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import Challenge, Difficulty, user as User
from app.routers.workspaces import get_orchestrator
from app.services.auth.clerk import require_auth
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


@pytest.mark.asyncio
async def test_workspace_endpoints_require_auth():
    app.dependency_overrides.clear()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.post(
            "/api/v1/workspaces/",
            json={"challenge_id": str(uuid.uuid4())},
        )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_workspace_api_crud_isolation_and_security(db_session, tmp_path: Path):
    suffix = uuid.uuid4().hex[:8]
    u1 = User(clerk_user_id=f"ws_u1_{suffix}", email=f"wsu1_{suffix}@example.com")
    u2 = User(clerk_user_id=f"ws_u2_{suffix}", email=f"wsu2_{suffix}@example.com")
    db_session.add_all([u1, u2])
    await db_session.flush()

    challenge = Challenge(
        title=f"WS Challenge {suffix}",
        slug=f"ws-chal-{suffix}",
        description="desc",
        difficulty=Difficulty.MEDIUM,
        created_by=u1.id,
        is_published=True,
    )
    db_session.add(challenge)
    await db_session.commit()

    runtime = FakeRuntime()
    orchestrator = WorkspaceOrchestrator(
        runtime=runtime,
        templates=TemplateRegistry(),
        base_workspace_dir=tmp_path,
        max_concurrent_workspaces=4,
    )
    app.dependency_overrides[get_orchestrator] = lambda: orchestrator

    try:
        _auth_as(u1.clerk_user_id)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # 1. Provision workspace
            create_res = await client.post(
                "/api/v1/workspaces/",
                json={"challenge_id": str(challenge.id), "template_id": "python-fastapi"},
            )
            assert create_res.status_code == 201
            ws_id = create_res.json()["id"]
            assert create_res.json()["status"] == "READY"

            # 2. Newly provisioned workspace starts empty
            list_res = await client.get(f"/api/v1/workspaces/{ws_id}/files")
            assert list_res.status_code == 200
            assert list_res.json()["entries"] == []

            # 2b. Create folder and file
            mkdir_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/files/mkdir",
                json={"path": "src"},
            )
            assert mkdir_res.status_code == 201

            init_write = await client.put(
                f"/api/v1/workspaces/{ws_id}/files/content",
                json={"path": "main.py", "content": "from fastapi import FastAPI\n"},
            )
            assert init_write.status_code == 200

            read_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/files/content",
                params={"path": "main.py"},
            )
            assert read_res.status_code == 200
            assert "FastAPI" in read_res.json()["content"]

            # 3. Write, rename, delete file
            write_res = await client.put(
                f"/api/v1/workspaces/{ws_id}/files/content",
                json={"path": "utils/helper.py", "content": "def add(a, b): return a + b\n"},
            )
            assert write_res.status_code == 200

            ws_after_write = await client.get(f"/api/v1/workspaces/{ws_id}")
            assert ws_after_write.json()["status"] == "ACTIVE"

            ren_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/files/rename",
                json={"old_path": "utils/helper.py", "new_path": "utils/math.py"},
            )
            assert ren_res.status_code == 204

            del_file_res = await client.delete(
                f"/api/v1/workspaces/{ws_id}/files",
                params={"path": "utils/math.py"},
            )
            assert del_file_res.status_code == 204

            # 4. Path traversal & oversized file blocked
            trav_read = await client.get(
                f"/api/v1/workspaces/{ws_id}/files/content",
                params={"path": "../../.env"},
            )
            assert trav_read.status_code == 400

            abs_write = await client.put(
                f"/api/v1/workspaces/{ws_id}/files/content",
                json={"path": "/etc/passwd", "content": "hack"},
            )
            assert abs_write.status_code == 400

            big_write = await client.put(
                f"/api/v1/workspaces/{ws_id}/files/content",
                json={"path": "big.txt", "content": "x" * 1_100_000},
            )
            assert big_write.status_code == 400

            # 5. Another user cannot access or delete this workspace
            _auth_as(u2.clerk_user_id)
            other_get = await client.get(f"/api/v1/workspaces/{ws_id}")
            other_files = await client.get(f"/api/v1/workspaces/{ws_id}/files")
            other_del = await client.delete(f"/api/v1/workspaces/{ws_id}")
            assert other_get.status_code == 404
            assert other_files.status_code == 404
            assert other_del.status_code == 404

            # 6. Owner destroys workspace cleanly
            _auth_as(u1.clerk_user_id)
            del_ws = await client.delete(f"/api/v1/workspaces/{ws_id}")
            assert del_ws.status_code == 204
            assert f"fake-{ws_id}" in runtime.destroyed
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(challenge)
        await db_session.delete(u1)
        await db_session.delete(u2)
        await db_session.commit()
