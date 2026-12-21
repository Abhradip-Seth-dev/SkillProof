import asyncio
import json
import os
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connection import asyncSessionlocal, get_db
from app.models.models import Workspace, WorkspaceStatus, user as User
from app.sandbox.runtime import SandboxHandle
from app.services.auth.clerk import verify_ws_token
from app.workspaces.orchestrator import WorkspaceOrchestrator
from app.workspaces.reaper import get_orchestrator

router = APIRouter(tags=["Terminal Gateway"])

MAX_INBOUND_FRAME_BYTES = 65_536  # 64 KB
ACTIVE_WS_STATUSES = {WorkspaceStatus.READY, WorkspaceStatus.ACTIVE}


async def get_ws_clerk_user_id(websocket: WebSocket) -> str:
    token = websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing token")
    return verify_ws_token(token)


@router.websocket("/ws/workspaces/{workspace_id}/terminal")
async def workspace_terminal_ws(
    websocket: WebSocket,
    workspace_id: UUID,
    orchestrator: WorkspaceOrchestrator = Depends(get_orchestrator),
):
    try:
        clerk_user_id = await get_ws_clerk_user_id(websocket)
    except HTTPException:
        await websocket.close(code=4401, reason="Unauthorized")
        return

    async with asyncSessionlocal() as db:
        db_user = await db.scalar(
            select(User).where(
                User.clerk_user_id == clerk_user_id,
                User.is_active == True,
            )
        )
        if db_user is None:
            await websocket.close(code=4401, reason="User not found or inactive")
            return

        workspace = await db.scalar(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.user_id == db_user.id,
            )
        )
        if workspace is None:
            await websocket.close(code=4404, reason="Workspace not found")
            return

        if workspace.status not in ACTIVE_WS_STATUSES or not workspace.runtime_id:
            await websocket.close(code=4409, reason="Workspace is not active")
            return

        runtime_id = workspace.runtime_id
        if workspace.status == WorkspaceStatus.READY:
            workspace.status = WorkspaceStatus.ACTIVE
            await db.commit()

    await websocket.accept()
    await websocket.send_json({"type": "status", "status": "READY"})

    handle = SandboxHandle(
        sandbox_id=runtime_id,
        workspace_id=str(workspace_id),
        runtime_name="docker-oci",
    )

    pty_session = await orchestrator._runtime.open_pty(handle, cols=80, rows=24)
    idle_timeout = int(os.getenv("SKILLPROOF_WS_IDLE_SECONDS", "1800"))
    last_db_touch = time.monotonic()

    async def _pump_stdout() -> None:
        while True:
            chunk = await pty_session.read(4096)
            if not chunk:
                await websocket.send_json({"type": "status", "status": "CLOSED"})
                break
            await websocket.send_json(
                {
                    "type": "stdout",
                    "data": chunk.decode("utf-8", errors="replace"),
                }
            )

    async def _pump_stdin() -> None:
        nonlocal last_db_touch
        while True:
            raw = await asyncio.wait_for(
                websocket.receive_text(),
                timeout=idle_timeout,
            )
            if len(raw.encode("utf-8")) > MAX_INBOUND_FRAME_BYTES:
                await websocket.send_json(
                    {"type": "error", "detail": "Frame exceeds 64KB limit"}
                )
                continue

            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json(
                    {"type": "error", "detail": "Invalid JSON frame"}
                )
                continue

            msg_type = msg.get("type")
            if msg_type == "stdin":
                data = msg.get("data", "")
                if isinstance(data, str) and data:
                    await pty_session.write(data.encode("utf-8"))
                    now_mono = time.monotonic()
                    if now_mono - last_db_touch >= 10.0:
                        last_db_touch = now_mono
                        now_utc = datetime.now(timezone.utc)
                        async with asyncSessionlocal() as touch_db:
                            await touch_db.execute(
                                update(Workspace)
                                .where(Workspace.id == workspace_id)
                                .values(
                                    last_activity_at=now_utc,
                                    expires_at=now_utc + timedelta(minutes=30),
                                )
                            )
                            await touch_db.commit()
            elif msg_type == "resize":
                cols = int(msg.get("cols", 80))
                rows = int(msg.get("rows", 24))
                await pty_session.resize(cols=cols, rows=rows)
            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

    stdout_task = asyncio.create_task(_pump_stdout())
    stdin_task = asyncio.create_task(_pump_stdin())

    try:
        done, pending = await asyncio.wait(
            {stdout_task, stdin_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in done:
            exc = task.exception()
            if exc and not isinstance(exc, (WebSocketDisconnect, asyncio.TimeoutError)):
                raise exc
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        for task in (stdout_task, stdin_task):
            if not task.done():
                task.cancel()
        await pty_session.close()
        try:
            await websocket.close()
        except Exception:
            pass
