import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import get_current_db_user
from app.db.connection import get_db
from app.models.models import (
    Challenge,
    Submission,
    SubmissionStatus,
    Workspace,
    WorkspaceSnapshot,
    WorkspaceStatus,
    user as User,
)
from app.schemas.submissions import SubmissionResponse
from app.schemas.workspaces import (
    DirCreateRequest,
    FileContentResponse,
    FileListResponse,
    FileRenameRequest,
    FileWriteRequest,
    WorkspaceCreate,
    WorkspaceResponse,
)
from app.services.queue_job.job_service import publish_submission_job
from app.workspaces.audit import record_execution_audit
from app.workspaces.files import (
    FileAccessError,
    FileNotFoundInWorkspaceError,
    create_workspace_dir,
    delete_workspace_file,
    list_workspace_files,
    read_workspace_file,
    rename_workspace_file,
    write_workspace_file,
)
from app.workspaces.orchestrator import (
    WorkspaceCapacityError,
    WorkspaceConflictError,
    WorkspaceNotFoundError,
    WorkspaceOrchestrator,
)
from app.workspaces.reaper import get_orchestrator
from app.workspaces.snapshots import UnsafeSnapshotError, create_workspace_snapshot
from app.workspaces.templates import TemplateNotFoundError

router = APIRouter(
    prefix="/api/v1/workspaces",
    tags=["Workspaces"],
)

EDITABLE_STATUSES = {WorkspaceStatus.READY, WorkspaceStatus.ACTIVE}


async def _get_owned_workspace(
    db: AsyncSession,
    workspace_id: UUID,
    user_id: UUID,
    require_active: bool = False,
) -> Workspace:
    workspace = await db.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.user_id == user_id,
        )
    )
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if require_active and workspace.status not in EDITABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Workspace is not active (status={workspace.status.value})",
        )
    return workspace


async def _touch_workspace_activity(
    db: AsyncSession,
    workspace: Workspace,
    ttl_minutes: int = 30,
) -> None:
    now = datetime.now(timezone.utc)
    workspace.last_activity_at = now
    workspace.expires_at = now + timedelta(minutes=ttl_minutes)
    if workspace.status == WorkspaceStatus.READY:
        workspace.status = WorkspaceStatus.ACTIVE
    await db.commit()


@router.post(
    "/",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_or_resume_workspace(
    payload: WorkspaceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
    orchestrator: WorkspaceOrchestrator = Depends(get_orchestrator),
):
    challenge = await db.scalar(
        select(Challenge).where(
            Challenge.id == payload.challenge_id,
            Challenge.is_published == True,
        )
    )
    if challenge is None:
        raise HTTPException(status_code=404, detail="Challenge not found")

    template_id = payload.template_id or "python-fastapi"
    try:
        ws = await orchestrator.provision_workspace(
            db=db,
            user_id=current_user.id,
            challenge=challenge,
            template_id=template_id,
        )
        await record_execution_audit(
            db=db,
            action="PROVISION",
            user_id=current_user.id,
            workspace_id=ws.id,
            command_redacted=f"template={template_id}",
            exit_code=0,
        )
        await db.commit()
        return ws
    except TemplateNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WorkspaceConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except WorkspaceCapacityError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


@router.get("/active", response_model=WorkspaceResponse | None)
async def get_active_workspace(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await db.scalar(
        select(Workspace).where(
            Workspace.user_id == current_user.id,
            Workspace.status.in_(EDITABLE_STATUSES),
        )
    )


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await _get_owned_workspace(db, workspace_id, current_user.id)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
    orchestrator: WorkspaceOrchestrator = Depends(get_orchestrator),
):
    try:
        await orchestrator.destroy_workspace(
            db=db,
            workspace_id=workspace_id,
            user_id=current_user.id,
        )
        await record_execution_audit(
            db=db,
            action="DESTROY",
            user_id=current_user.id,
            workspace_id=workspace_id,
            exit_code=0,
        )
        await db.commit()
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{workspace_id}/files", response_model=FileListResponse)
async def list_files(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    entries = list_workspace_files(Path(ws.host_workspace_path))
    return {"workspace_id": ws.id, "entries": entries}


@router.get("/{workspace_id}/files/content", response_model=FileContentResponse)
async def get_file_content(
    workspace_id: UUID,
    path: str = Query(min_length=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    try:
        content = read_workspace_file(Path(ws.host_workspace_path), path)
        return {"path": path, "content": content}
    except FileNotFoundInWorkspaceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileAccessError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/{workspace_id}/files/content", response_model=FileContentResponse)
async def put_file_content(
    workspace_id: UUID,
    payload: FileWriteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    try:
        write_workspace_file(
            Path(ws.host_workspace_path), payload.path, payload.content
        )
    except FileAccessError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await _touch_workspace_activity(db, ws)
    return {"path": payload.path, "content": payload.content}


@router.post("/{workspace_id}/files/rename", status_code=status.HTTP_204_NO_CONTENT)
async def rename_file(
    workspace_id: UUID,
    payload: FileRenameRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    try:
        rename_workspace_file(
            Path(ws.host_workspace_path), payload.old_path, payload.new_path
        )
    except FileNotFoundInWorkspaceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileAccessError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await _touch_workspace_activity(db, ws)


@router.post("/{workspace_id}/files/mkdir", status_code=status.HTTP_201_CREATED)
async def make_directory(
    workspace_id: UUID,
    payload: DirCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    try:
        create_workspace_dir(Path(ws.host_workspace_path), payload.path)
    except FileAccessError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await _touch_workspace_activity(db, ws)
    return {"path": payload.path}


@router.delete("/{workspace_id}/files", status_code=status.HTTP_204_NO_CONTENT)
async def remove_file(
    workspace_id: UUID,
    path: str = Query(min_length=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    try:
        delete_workspace_file(Path(ws.host_workspace_path), path)
    except FileNotFoundInWorkspaceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileAccessError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await _touch_workspace_activity(db, ws)


@router.post(
    "/{workspace_id}/submit",
    response_model=SubmissionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_workspace_snapshot(
    workspace_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    ws = await _get_owned_workspace(
        db, workspace_id, current_user.id, require_active=True
    )
    prev_status = ws.status
    ws.status = WorkspaceStatus.SNAPSHOTTING
    await db.flush()

    snapshot_dir = Path(
        os.getenv("SKILLPROOF_SNAPSHOTS_DIR", "/tmp/skillproof_snapshots")
    )
    submission_id = uuid.uuid4()
    try:
        artifact = create_workspace_snapshot(
            ws_dir=Path(ws.host_workspace_path),
            snapshot_dir=snapshot_dir,
            submission_id=submission_id,
        )
    except UnsafeSnapshotError as exc:
        ws.status = prev_status
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    lang = (
        "javascript"
        if ws.template_id.startswith(("node", "react"))
        else "python"
    )
    main_file = Path(ws.host_workspace_path) / "main.py"
    source_preview = (
        main_file.read_text(encoding="utf-8", errors="replace")
        if main_file.exists()
        else f"# snapshot:{submission_id}"
    )

    snapshot_id = uuid.uuid4()
    submission = Submission(
        id=submission_id,
        user_id=current_user.id,
        challenge_id=ws.challenge_id,
        language=lang,
        source_code=source_preview,
        status=SubmissionStatus.QUEUED,
        workspace_id=ws.id,
        snapshot_id=snapshot_id,
    )
    snapshot = WorkspaceSnapshot(
        id=snapshot_id,
        workspace_id=ws.id,
        submission_id=submission_id,
        archive_path=str(artifact.archive_path),
        sha256=artifact.sha256,
        size_bytes=artifact.size_bytes,
    )
    ws.status = WorkspaceStatus.ACTIVE
    db.add(submission)
    db.add(snapshot)
    await record_execution_audit(
        db=db,
        action="SNAPSHOT",
        user_id=current_user.id,
        workspace_id=ws.id,
        command_redacted=f"submission={submission_id} bytes={artifact.size_bytes}",
        exit_code=0,
    )
    await db.commit()
    await db.refresh(submission)

    await publish_submission_job(str(submission.id))
    return submission
