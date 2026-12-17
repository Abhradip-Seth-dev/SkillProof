from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.models import (
    SubmissionResultStatus,
    SubmissionStatus,
    SubmissionVerdict,
)


class SubmissionCreate(BaseModel):
    challenge_id: UUID
    language: str = Field(min_length=1, max_length=50)
    source_code: str = Field(min_length=1)


class SubmissionResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    status: SubmissionStatus

    model_config = ConfigDict(from_attributes=True)


class SubmissionSummaryResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    language: str
    status: SubmissionStatus
    verdict: SubmissionVerdict | None = None
    total_tests: int
    passed_tests: int
    score: float
    execution_time: float | None = None
    memory_used: int | None = None
    submitted_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class SubmissionListResponse(BaseModel):
    items: list[SubmissionSummaryResponse]
    page: int
    limit: int
    total: int


class SubmissionDetailResponse(SubmissionSummaryResponse):
    source_code: str


class SubmissionStatusResponse(BaseModel):
    id: UUID
    status: SubmissionStatus
    verdict: SubmissionVerdict | None = None
    total_tests: int
    passed_tests: int
    score: float
    execution_time: float | None = None
    memory_used: int | None = None
    submitted_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class SubmissionResultResponse(BaseModel):
    id: UUID
    test_case_id: UUID
    is_hidden: bool
    status: SubmissionResultStatus
    actual_output: str | None = None
    execution_time: float | None = None
    memory_used: int | None = None
    error_message: str | None = None
    created_at: datetime
