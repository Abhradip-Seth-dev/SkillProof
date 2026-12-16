from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SkillResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None
    category: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
