from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import EvidenceReport


async def generate_evidence_report(
    db: AsyncSession,
    submission_id: UUID,
    user_id: UUID,
    challenge_id: UUID,
    passed_test_cases: int,
    total_test_cases: int,
    execution_time: float | None,
    memory_used: float | None,
    skills_demonstrated: list[str],
    weakness_indicators: list[str],
    commit: bool = True,
) -> EvidenceReport:
    if total_test_cases < 0 or passed_test_cases < 0:
        raise ValueError("Test case counts cannot be negative")

    if passed_test_cases > total_test_cases:
        raise ValueError("Passed test cases cannot exceed total test cases")

    if total_test_cases == 0:
        assessment = "Insufficient evaluation data to assess performance."
    else:
        percentage = (passed_test_cases / total_test_cases) * 100

        assessment = (
            f"Passed {passed_test_cases} out of {total_test_cases} "
            f"test cases ({percentage:.1f}%). "
        )

        if percentage == 100:
            assessment += "All test cases passed."
        elif percentage >= 70:
            assessment += "Good performance, with some areas for improvement."
        else:
            assessment += "Performance needs improvement."

    report = EvidenceReport(
        submission_id=submission_id,
        user_id=user_id,
        challenge_id=challenge_id,
        passed_test_cases=passed_test_cases,
        total_test_cases=total_test_cases,
        execution_time=execution_time,
        memory_used=memory_used,
        skills_demonstrated=skills_demonstrated,
        weakness_indicators=weakness_indicators,
        assessment_summary=assessment,
    )

    db.add(report)
    if commit:
        await db.commit()
        await db.refresh(report)
    else:
        await db.flush()

    return report


async def get_my_evidence_reports(
    db: AsyncSession,
    user_id: UUID,
    skip: int = 0,
    limit: int = 10,
) -> list[EvidenceReport]:
    result = await db.scalars(
        select(EvidenceReport)
        .where(EvidenceReport.user_id == user_id)
        .order_by(EvidenceReport.created_at.desc(), EvidenceReport.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.all())


async def get_evidence_report_by_id(
    db: AsyncSession,
    report_id: int,
    user_id: UUID,
) -> EvidenceReport:
    report = await db.scalar(
        select(EvidenceReport).where(
            EvidenceReport.id == report_id,
            EvidenceReport.user_id == user_id,
        )
    )
    if not report:
        raise HTTPException(status_code=404, detail="Evidence report not found")
    return report

