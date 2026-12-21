from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import get_current_db_user
from app.db.connection import get_db
from app.models.models import user as User
from app.schemas.skill_analytics import SkillAnalyticsResponse
from app.services.skill_analytics.skill_analytics_service import (
    get_user_skill_analytics,
)

router = APIRouter(
    prefix="/analytics",
    tags=["Skill Analytics"],
)


@router.get("/skills", response_model=SkillAnalyticsResponse)
async def get_my_skill_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_user_skill_analytics(db=db, user_id=current_user.id)
