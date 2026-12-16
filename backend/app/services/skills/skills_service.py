from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Skill


async def get_all_skills(db: AsyncSession):
    return (await db.scalars(select(Skill).order_by(Skill.name))).all()
