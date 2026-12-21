from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Challenge,
    EvidenceReport,
    Submission,
    SubmissionVerdict,
)


async def get_developer_dashboard(
    db: AsyncSession,
    user_id: UUID,
    recent_limit: int = 5,
) -> dict:
    # Aggregate submission counts and test-case pass rate in one query
    agg_row = (
        await db.execute(
            select(
                func.count(Submission.id),
                func.count(distinct(Submission.challenge_id)),
                func.coalesce(func.sum(Submission.passed_tests), 0),
                func.coalesce(func.sum(Submission.total_tests), 0),
            ).where(Submission.user_id == user_id)
        )
    ).one()

    total_submissions, total_challenges_attempted, total_passed, total_tests = agg_row

    solved_challenges = await db.scalar(
        select(func.count(distinct(Submission.challenge_id))).where(
            Submission.user_id == user_id,
            Submission.verdict == SubmissionVerdict.PASSED,
        )
    ) or 0

    overall_test_pass_rate = (
        round((total_passed / total_tests) * 100, 2) if total_tests > 0 else 0.0
    )

    # Collect unique skills demonstrated from user's evidence reports
    report_skills_rows = (
        await db.scalars(
            select(EvidenceReport.skills_demonstrated).where(
                EvidenceReport.user_id == user_id
            )
        )
    ).all()

    skills_set: set[str] = set()
    for skills in report_skills_rows:
        if skills:
            skills_set.update(skills)

    # Fetch recent submission activity with challenge metadata
    recent_rows = (
        await db.execute(
            select(Submission, Challenge.title, Challenge.slug)
            .join(Challenge, Submission.challenge_id == Challenge.id)
            .where(Submission.user_id == user_id)
            .order_by(Submission.submitted_at.desc())
            .limit(recent_limit)
        )
    ).all()

    recent_submissions = [
        {
            "id": sub.id,
            "challenge_id": sub.challenge_id,
            "challenge_title": title,
            "challenge_slug": slug,
            "language": sub.language,
            "status": sub.status,
            "verdict": sub.verdict,
            "score": sub.score,
            "passed_tests": sub.passed_tests,
            "total_tests": sub.total_tests,
            "submitted_at": sub.submitted_at,
            "completed_at": sub.completed_at,
        }
        for sub, title, slug in recent_rows
    ]

    return {
        "total_challenges_attempted": total_challenges_attempted,
        "solved_challenges": solved_challenges,
        "total_submissions": total_submissions,
        "overall_test_pass_rate": overall_test_pass_rate,
        "skills_demonstrated": sorted(skills_set),
        "recent_submissions": recent_submissions,
    }
