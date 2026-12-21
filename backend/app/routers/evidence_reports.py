from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import get_current_db_user
from app.db.connection import get_db
from app.models.models import user as User
from app.schemas.evidence_reports import EvidenceReportResponse
from app.services.evidence_reports.evidence_reports import (
    get_evidence_report_by_id,
    get_my_evidence_reports,
)

router = APIRouter(
    prefix="/evidence-reports",
    tags=["Evidence Reports"],
)


@router.get("/me", response_model=list[EvidenceReportResponse])
async def list_my_evidence_reports(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_my_evidence_reports(
        db=db,
        user_id=current_user.id,
        skip=skip,
        limit=limit,
    )


@router.get("/{report_id}", response_model=EvidenceReportResponse)
async def get_evidence_report(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_evidence_report_by_id(
        db=db,
        report_id=report_id,
        user_id=current_user.id,
    )
