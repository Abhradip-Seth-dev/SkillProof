from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.models import WorkspaceStatus


class WorkspaceCreate(BaseModel):
    challenge_id: UUID
    template_id: str | None = Field(default=None, min_length=1, max_length=64)


class WorkspaceResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    template_id: str
    status: WorkspaceStatus
    cpu_limit: float
    memory_limit_mb: int
    pids_limit: int
    last_activity_at: datetime
    expires_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FileEntry(BaseModel):
    name: str
    path: str
    is_dir: bool
    size_bytes: int | None = None


class FileListResponse(BaseModel):
    workspace_id: UUID
    entries: list[FileEntry]


class FileContentResponse(BaseModel):
    path: str
    content: str


class FileWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=512)
    content: str


class FileRenameRequest(BaseModel):
    old_path: str = Field(min_length=1, max_length=512)
    new_path: str = Field(min_length=1, max_length=512)


class DirCreateRequest(BaseModel):
    path: str = Field(min_length=1, max_length=512)
