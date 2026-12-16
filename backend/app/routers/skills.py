from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connection import get_db
from app.schemas.skills import SkillResponse
from app.services.skills.skills_service import get_all_skills

router = APIRouter(prefix="/api/v1/skills", tags=["Skills"])


@router.get("/", response_model=list[SkillResponse])
async def list_skills(db: AsyncSession = Depends(get_db)):
    return await get_all_skills(db)
