from datetime import datetime
from typing import Literal

from pydantic import BaseModel

TrendType = Literal["improving", "declining", "stable", "insufficient_data"]


class SkillAnalyticsItem(BaseModel):
    skill_name: str
    challenges_attempted: int
    challenges_solved: int
    test_case_pass_rate: float | None = None
    average_execution_time: float | None = None
    average_memory_used: float | None = None
    recent_trend: TrendType
    last_demonstrated_at: datetime | None = None
    has_sufficient_data: bool


class SkillAnalyticsResponse(BaseModel):
    skills: list[SkillAnalyticsItem]
