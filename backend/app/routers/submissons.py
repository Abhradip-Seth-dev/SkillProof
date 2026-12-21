from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import get_current_db_user
from app.db.connection import get_db
from app.models.models import Submission, SubmissionVerdict, user as User
from app.schemas.submissions import (
    SubmissionCreate,
    SubmissionDetailResponse,
    SubmissionListResponse,
    SubmissionResponse,
    SubmissionResultResponse,
    SubmissionStatusResponse,
)
from app.services.queue_job.job_service import publish_submission_job
from app.services.submissons.submisson_service import (
    create_submisson,
    get_submission_by_id,
    get_submission_results,
    list_my_submissions,
)

router = APIRouter(
    prefix="/api/v1/submissions",
    tags=["submissions"],
)


@router.post("/", response_model=SubmissionResponse)
async def submit_code(
    payload: SubmissionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    submission = await create_submisson(
        db=db, payload=payload, current_user=current_user
    )
    await publish_submission_job(str(submission.id))
    return submission


@router.get("/", response_model=SubmissionListResponse)
async def get_my_submissions(
    challenge_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await list_my_submissions(
        db=db,
        current_user=current_user,
        challenge_id=challenge_id,
        page=page,
        limit=limit,
    )


@router.get("/my-challenge-ids")
async def get_my_submitted_challenge_ids(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    submitted = (
        await db.scalars(
            select(distinct(Submission.challenge_id)).where(
                Submission.user_id == current_user.id
            )
        )
    ).all()
    passed = (
        await db.scalars(
            select(distinct(Submission.challenge_id)).where(
                Submission.user_id == current_user.id,
                Submission.verdict == SubmissionVerdict.PASSED,
            )
        )
    ).all()
    return {
        "submitted_challenge_ids": [str(cid) for cid in submitted],
        "passed_challenge_ids": [str(cid) for cid in passed],
    }


@router.get("/{submission_id}", response_model=SubmissionDetailResponse)
async def get_submission_details(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_submission_by_id(
        db=db,
        submission_id=submission_id,
        current_user=current_user,
    )


@router.get("/{submission_id}/status", response_model=SubmissionStatusResponse)
async def get_submission_status(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_submission_by_id(
        db=db,
        submission_id=submission_id,
        current_user=current_user,
    )


@router.get("/{submission_id}/results", response_model=list[SubmissionResultResponse])
async def get_submission_test_results(
    submission_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_submission_results(
        db=db,
        submission_id=submission_id,
        current_user=current_user,
    )
