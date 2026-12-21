import uuid

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.models import (
    Challenge,
    ChallengeSkill,
    ExecutionMode,
    Skill,
    TestCase,
)
from app.schemas.challenges import ChallengeUpdate, TestCaseCreate


def _serialize_challenge(
    challenge: Challenge,
    examples: list[TestCase] | None = None,
) -> dict:
    skills = [
        cs.skill.name
        for cs in (challenge.challenge_skills or [])
        if cs.skill is not None
    ]
    return {
        "id": challenge.id,
        "title": challenge.title,
        "slug": challenge.slug,
        "description": challenge.description,
        "difficulty": challenge.difficulty,
        "category": challenge.category,
        "execution_mode": challenge.execution_mode,
        "estimated_time_minutes": challenge.estimated_time_minutes,
        "required_execution_environment": challenge.required_execution_environment,
        "starter_structure": challenge.starter_structure,
        "evaluation_rubric": challenge.evaluation_rubric,
        "sample_data_and_config": challenge.sample_data_and_config,
        "constraints": challenge.constraints,
        "input_format": challenge.input_format,
        "output_format": challenge.output_format,
        "explanation": challenge.explanation,
        "is_published": challenge.is_published,
        "time_limit": challenge.time_limit,
        "memory_limit": challenge.memory_limit,
        "skills": skills,
        "examples": examples or [],
    }


async def get_all_challenges(
    db: AsyncSession,
    difficulty: str | None = None,
    category: str | None = None,
    execution_mode: ExecutionMode | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
):
    query = select(Challenge).where(Challenge.is_published == True)

    if difficulty:
        query = query.where(Challenge.difficulty == difficulty)
    if category:
        query = query.where(Challenge.category == category)
    if execution_mode:
        query = query.where(Challenge.execution_mode == execution_mode)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.where(
            or_(
                Challenge.title.ilike(pattern),
                Challenge.description.ilike(pattern),
            )
        )

    total = await db.scalar(
        select(func.count()).select_from(query.subquery())
    )
    query = (
        query.options(
            selectinload(Challenge.challenge_skills).selectinload(
                ChallengeSkill.skill
            )
        )
        .order_by(Challenge.created_at.asc(), Challenge.title.asc())
        .offset((page - 1) * limit)
        .limit(limit)
    )

    challenges = (await db.scalars(query)).all()

    return {
        "items": [_serialize_challenge(c) for c in challenges],
        "total": total or 0,
        "page": page,
        "limit": limit,
    }


async def get_challenge_by_id(
    db: AsyncSession,
    challenge_id: uuid.UUID,
    include_unpublished: bool = False,
):
    query = (
        select(Challenge)
        .options(
            selectinload(Challenge.challenge_skills).selectinload(
                ChallengeSkill.skill
            )
        )
        .where(Challenge.id == challenge_id)
    )
    if not include_unpublished:
        query = query.where(Challenge.is_published == True)

    challenge = await db.scalar(query)
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    public_examples = list(
        (
            await db.scalars(
                select(TestCase)
                .where(
                    TestCase.challenge_id == challenge.id,
                    TestCase.is_hidden == False,
                )
                .order_by(TestCase.sequence.asc())
            )
        ).all()
    )

    return _serialize_challenge(challenge, examples=public_examples)


async def update_challenge(
    db: AsyncSession,
    challenge_id: uuid.UUID,
    payload: ChallengeUpdate,
):
    challenge = await db.scalar(
        select(Challenge)
        .options(
            selectinload(Challenge.challenge_skills).selectinload(
                ChallengeSkill.skill
            )
        )
        .where(Challenge.id == challenge_id)
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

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
    return await get_challenge_by_id(
        db, challenge_id=challenge_id, include_unpublished=True
    )


async def create_test_case(
    db: AsyncSession,
    challenge_id: uuid.UUID,
    payload: TestCaseCreate,
):
    exists = await db.scalar(
        select(Challenge.id).where(Challenge.id == challenge_id)
    )
    if not exists:
        raise HTTPException(status_code=404, detail="Challenge not found")

    test_case = TestCase(
        challenge_id=challenge_id,
        **payload.model_dump(),
    )
    db.add(test_case)
    await db.commit()
    await db.refresh(test_case)
    return test_case
