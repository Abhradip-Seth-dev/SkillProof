from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceReportBase(BaseModel):
    passed_test_cases: int = Field(ge=0)
    total_test_cases: int = Field(ge=0)

    execution_time: float | None = None
    memory_used: float | None = None

    skills_demonstrated: list[str] = Field(default_factory=list)
    weakness_indicators: list[str] = Field(default_factory=list)

    assessment_summary: str | None = None


class EvidenceReportCreate(EvidenceReportBase):
    submission_id: UUID
    user_id: UUID
    challenge_id: UUID


class EvidenceReportResponse(EvidenceReportBase):
    id: int
    submission_id: UUID
    user_id: UUID
    challenge_id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
