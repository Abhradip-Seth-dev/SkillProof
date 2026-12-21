import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import require_admin
from app.db.connection import get_db
from app.models.models import ExecutionMode
from app.schemas.challenges import (
    ChallengeListResponse,
    ChallengeResponse,
    ChallengeUpdate,
    TestCaseCreate,
    TestCaseResponse,
)
from app.services.challanges.challenges_service import (
    create_test_case,
    get_all_challenges,
    get_challenge_by_id,
    update_challenge,
)

router = APIRouter(prefix="/api/v1/challenges", tags=["challanges"])


@router.get("/", response_model=ChallengeListResponse)
async def list_challenges(
    difficulty: str | None = None,
    category: str | None = None,
    execution_mode: ExecutionMode | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    return await get_all_challenges(
        db=db,
        difficulty=difficulty,
        category=category,
        execution_mode=execution_mode,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/{challenge_id}", response_model=ChallengeResponse)
async def get_challenge(
    challenge_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    return await get_challenge_by_id(db, challenge_id)


@router.patch("/{challenge_id}", response_model=ChallengeResponse)
async def patch_challenge(
    challenge_id: uuid.UUID,
    payload: ChallengeUpdate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin),
):
    return await update_challenge(db=db, challenge_id=challenge_id, payload=payload)


@router.post(
    "/{challenge_id}/test-cases",
    response_model=TestCaseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_test_case(
    challenge_id: uuid.UUID,
    payload: TestCaseCreate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin),
):
    return await create_test_case(db=db, challenge_id=challenge_id, payload=payload)
