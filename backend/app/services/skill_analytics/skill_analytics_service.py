from collections import defaultdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    ChallengeSkill,
    EvidenceReport,
    Skill,
    Submission,
    SubmissionVerdict,
)


def _compute_trend(pass_rates: list[float]) -> str:
    if len(pass_rates) < 2:
        return "insufficient_data"

    mid = len(pass_rates) // 2
    older_avg = sum(pass_rates[:mid]) / mid
    newer_avg = sum(pass_rates[mid:]) / (len(pass_rates) - mid)
    delta = newer_avg - older_avg

    if delta > 5.0:
        return "improving"
    if delta < -5.0:
        return "declining"
    return "stable"


async def get_user_skill_analytics(
    db: AsyncSession,
    user_id: UUID,
) -> dict:
    rows = (
        await db.execute(
            select(Submission, Skill.name, EvidenceReport)
            .join(
                ChallengeSkill,
                ChallengeSkill.challenge_id == Submission.challenge_id,
            )
            .join(Skill, Skill.id == ChallengeSkill.skill_id)
            .outerjoin(
                EvidenceReport,
                EvidenceReport.submission_id == Submission.id,
            )
            .where(Submission.user_id == user_id)
            .order_by(Submission.submitted_at.asc())
        )
    ).all()

    grouped: dict[str, dict] = defaultdict(
        lambda: {
            "attempted_challenges": set(),
            "solved_challenges": set(),
            "passed_tests": 0,
            "total_tests": 0,
            "exec_times": [],
            "memory_values": [],
            "pass_rates": [],
            "last_demonstrated_at": None,
        }
    )

    for sub, skill_name, report in rows:
        bucket = grouped[skill_name]
        bucket["attempted_challenges"].add(sub.challenge_id)

        if sub.verdict == SubmissionVerdict.PASSED:
            bucket["solved_challenges"].add(sub.challenge_id)

        if sub.total_tests > 0:
            bucket["passed_tests"] += sub.passed_tests
            bucket["total_tests"] += sub.total_tests
            bucket["pass_rates"].append((sub.passed_tests / sub.total_tests) * 100)

        if sub.execution_time is not None:
            bucket["exec_times"].append(sub.execution_time)

        if sub.memory_used is not None:
            bucket["memory_values"].append(float(sub.memory_used))

        demonstrated_at: datetime | None = None
        if report is not None and skill_name in (report.skills_demonstrated or []):
            demonstrated_at = report.created_at
        elif sub.verdict == SubmissionVerdict.PASSED:
            demonstrated_at = sub.completed_at or sub.submitted_at

        if demonstrated_at is not None and (
            bucket["last_demonstrated_at"] is None
            or demonstrated_at > bucket["last_demonstrated_at"]
        ):
            bucket["last_demonstrated_at"] = demonstrated_at

    skills_output = []
    for skill_name in sorted(grouped):
        bucket = grouped[skill_name]
        total_tests = bucket["total_tests"]
        has_sufficient_data = total_tests > 0

        test_case_pass_rate = (
            round((bucket["passed_tests"] / total_tests) * 100, 2)
            if has_sufficient_data
            else None
        )
        avg_exec = (
            round(sum(bucket["exec_times"]) / len(bucket["exec_times"]), 4)
            if bucket["exec_times"]
            else None
        )
        avg_mem = (
            round(sum(bucket["memory_values"]) / len(bucket["memory_values"]), 2)
            if bucket["memory_values"]
            else None
        )

        skills_output.append(
            {
                "skill_name": skill_name,
                "challenges_attempted": len(bucket["attempted_challenges"]),
                "challenges_solved": len(bucket["solved_challenges"]),
                "test_case_pass_rate": test_case_pass_rate,
                "average_execution_time": avg_exec,
                "average_memory_used": avg_mem,
                "recent_trend": _compute_trend(bucket["pass_rates"]),
                "last_demonstrated_at": bucket["last_demonstrated_at"],
                "has_sufficient_data": has_sufficient_data,
            }
        )

    return {"skills": skills_output}
