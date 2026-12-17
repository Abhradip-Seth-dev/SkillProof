from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.languages import SUPPORTED_LANGUAGES
from app.models.models import (
    Challenge,
    Submission,
    SubmissionResult,
    SubmissionStatus,
    TestCase,
    user as User,
)
from app.schemas.submissions import SubmissionCreate


async def create_submisson(
    db: AsyncSession,
    payload: SubmissionCreate,
    current_user: User,
):
    if payload.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Language not supported")

    challenge = await db.scalar(
        select(Challenge).where(
            Challenge.id == payload.challenge_id,
            Challenge.is_published == True,
        )
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    submisson = Submission(
        user_id=current_user.id,
        challenge_id=payload.challenge_id,
        language=payload.language,
        source_code=payload.source_code,
        status=SubmissionStatus.QUEUED,
    )

    try:
        db.add(submisson)
        await db.commit()
        await db.refresh(submisson)
        return submisson
    except Exception:
        await db.rollback()
        raise


async def list_my_submissions(
    db: AsyncSession,
    current_user: User,
    challenge_id: UUID | None = None,
    page: int = 1,
    limit: int = 10,
):
    query = select(Submission).where(Submission.user_id == current_user.id)

    if challenge_id is not None:
        query = query.where(Submission.challenge_id == challenge_id)

    total = await db.scalar(
        select(func.count()).select_from(query.subquery())
    )
    query = (
        query.order_by(Submission.submitted_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    items = (await db.scalars(query)).all()

    return {
        "items": items,
        "total": total or 0,
        "page": page,
        "limit": limit,
    }


async def get_submission_by_id(
    db: AsyncSession,
    submission_id: UUID,
    current_user: User,
) -> Submission:
    submission = await db.scalar(
        select(Submission).where(Submission.id == submission_id)
    )
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    if (
        submission.user_id != current_user.id
        and current_user.role.upper() != "ADMIN"
    ):
        raise HTTPException(
            status_code=403,
            detail="Not authorized to access this submission",
        )

    return submission


async def get_submission_results(
    db: AsyncSession,
    submission_id: UUID,
    current_user: User,
):
    await get_submission_by_id(db, submission_id, current_user)
    is_admin = current_user.role.upper() == "ADMIN"

    rows = (
        await db.execute(
            select(SubmissionResult, TestCase.is_hidden)
            .join(TestCase, SubmissionResult.test_case_id == TestCase.id)
            .where(SubmissionResult.submission_id == submission_id)
            .order_by(TestCase.sequence.asc())
        )
    ).all()

    results = []
    for result, is_hidden in rows:
        hide_details = is_hidden and not is_admin
        results.append(
            {
                "id": result.id,
                "test_case_id": result.test_case_id,
                "is_hidden": is_hidden,
                "status": result.status,
                "actual_output": None if hide_details else result.actual_output,
                "execution_time": result.execution_time,
                "memory_used": result.memory_used,
                "error_message": None if hide_details else result.error_message,
                "created_at": result.created_at,
            }
        )

    return results
