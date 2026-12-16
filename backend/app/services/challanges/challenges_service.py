import uuid

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Challenge, ChallengeSkill, Skill, TestCase
from app.schemas.challenges import ChallengeUpdate, TestCaseCreate


async def get_all_challenges(
    db: AsyncSession,
    difficulty: str | None = None,
    page: int = 1,
    limit: int = 10,
):
    query = select(Challenge).where(Challenge.is_published == True)

    if difficulty:
        query = query.where(Challenge.difficulty == difficulty)

    total = await db.scalar(
        select(func.count()).select_from(query.subquery())
    )
    query = query.offset((page - 1) * limit).limit(limit)

    challenges = (await db.scalars(query)).all()

    return {
        "items": challenges,
        "total": total or 0,
        "page": page,
        "limit": limit,
    }


async def get_challenge_by_id(db: AsyncSession, challenge_id: uuid.UUID):
    challenge = await db.scalar(
        select(Challenge).where(Challenge.id == challenge_id)
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")
    return challenge


async def update_challenge(
    db: AsyncSession,
    challenge_id: uuid.UUID,
    payload: ChallengeUpdate,
):
    challenge = await get_challenge_by_id(db, challenge_id)
    data = payload.model_dump(exclude_unset=True)
    skill_ids = data.pop("skill_ids", None)

    for field, value in data.items():
        setattr(challenge, field, value)

    if skill_ids is not None:
        unique_skill_ids = list(dict.fromkeys(skill_ids))
        if unique_skill_ids:
            existing_ids = set(
                (
                    await db.scalars(
                        select(Skill.id).where(Skill.id.in_(unique_skill_ids))
                    )
                ).all()
            )
            missing = [str(sid) for sid in unique_skill_ids if sid not in existing_ids]
            if missing:
                raise HTTPException(
                    status_code=404,
                    detail=f"Skills not found: {', '.join(missing)}",
                )

        await db.execute(
            delete(ChallengeSkill).where(
                ChallengeSkill.challenge_id == challenge_id
            )
        )
        for sid in unique_skill_ids:
            db.add(ChallengeSkill(challenge_id=challenge_id, skill_id=sid))

    await db.commit()
    await db.refresh(challenge)
    return challenge


async def create_test_case(
    db: AsyncSession,
    challenge_id: uuid.UUID,
    payload: TestCaseCreate,
):
    await get_challenge_by_id(db, challenge_id)

    test_case = TestCase(
        challenge_id=challenge_id,
        **payload.model_dump(),
    )
    db.add(test_case)
    await db.commit()
    await db.refresh(test_case)
    return test_case
