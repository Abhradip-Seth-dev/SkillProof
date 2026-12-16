from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.models import Difficulty


class ChallengeResponse(BaseModel):
    id: UUID
    title: str
    slug: str
    description: str
    difficulty: Difficulty
    constraints: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    explanation: str | None = None
    is_published: bool = False
    time_limit: int | None = None
    memory_limit: int | None = None

    model_config = ConfigDict(from_attributes=True)


class ChallengeListResponse(BaseModel):
    items: list[ChallengeResponse]
    page: int
    limit: int
    total: int


class ChallengeCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    slug: str = Field(min_length=3, max_length=255)
    description: str
    difficulty: Difficulty

    constraints: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    explanation: str | None = None

    time_limit: int = Field(gt=0)
    memory_limit: int = Field(gt=0)

    skill_ids: list[UUID] = []


class ChallengeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    slug: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = None
    difficulty: Difficulty | None = None

    constraints: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    explanation: str | None = None

    is_published: bool | None = None
    time_limit: int | None = Field(default=None, gt=0)
    memory_limit: int | None = Field(default=None, gt=0)

    skill_ids: list[UUID] | None = None


class TestCaseCreate(BaseModel):
    input_data: str
    expected_output: str
    is_hidden: bool = False
    points: int = Field(default=1, ge=0)
    sequence: int = Field(ge=0)


class TestCaseResponse(BaseModel):
    id: UUID
    challenge_id: UUID
    input_data: str
    expected_output: str
    is_hidden: bool
    points: int
    sequence: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
