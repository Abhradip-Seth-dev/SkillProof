from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.models import SubmissionStatus, SubmissionVerdict


class RecentSubmissionItem(BaseModel):
    id: UUID
    challenge_id: UUID
    challenge_title: str
    challenge_slug: str
    language: str
    status: SubmissionStatus
    verdict: SubmissionVerdict | None = None
    score: float
    passed_tests: int
    total_tests: int
    submitted_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DeveloperDashboardResponse(BaseModel):
    total_challenges_attempted: int
    solved_challenges: int
    total_submissions: int
    overall_test_pass_rate: float
    skills_demonstrated: list[str]
    recent_submissions: list[RecentSubmissionItem]
