import os
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Challenge,
    ChallengeSkill,
    Skill,
    Submission,
    SubmissionResult,
    SubmissionStatus,
    SubmissionVerdict,
    TestCase,
    UserSkill,
    WorkspaceSnapshot,
)
from app.sandbox.docker_runtime import DockerSandboxRuntime
from app.sandbox.runtime import SandboxRuntime
from app.services.evaluation_service.sandbox_runner import evaluate_in_clean_sandbox
from app.services.evidence_reports.evidence_reports import generate_evidence_report
from app.workspaces.audit import record_execution_audit


async def process_submission(
    db: AsyncSession,
    submission_id: UUID,
    runtime: SandboxRuntime | None = None,
    eval_image: str | None = None,
):
    # 1. Fetch and lock the submission
    result = await db.execute(
        select(Submission)
        .where(Submission.id == submission_id)
        .with_for_update()
    )
    submission = result.scalar_one_or_none()

    if submission is None:
        print(f"Submission not found: {submission_id}")
        return None

    # 2. Prevent duplicate evaluation
    if submission.status != SubmissionStatus.QUEUED:
        print(f"Submission already processed or in progress: {submission_id}")
        return None

    # 3. Fetch its challenge
    challenge = await db.scalar(
        select(Challenge).where(Challenge.id == submission.challenge_id)
    )
    if challenge is None:
        raise ValueError("Challenge not found")

    # 4. Fetch all test cases, including hidden ones
    test_cases = list(
        (
            await db.scalars(
                select(TestCase)
                .where(TestCase.challenge_id == challenge.id)
                .order_by(TestCase.sequence)
            )
        ).all()
    )
    if not test_cases:
        raise ValueError("No test cases found for challenge")

    skill_names = list(
        (
            await db.scalars(
                select(Skill.name)
                .join(ChallengeSkill, ChallengeSkill.skill_id == Skill.id)
                .where(ChallengeSkill.challenge_id == challenge.id)
            )
        ).all()
    )

    # 5. Mark submission PROCESSING before evaluation
    submission.status = SubmissionStatus.PROCESSING
    await db.commit()

    try:
        # 6. Always evaluate in a clean isolated sandbox (no fake placeholder pass)
        active_runtime = runtime or DockerSandboxRuntime()
        snapshot = (
            await db.scalar(
                select(WorkspaceSnapshot).where(
                    WorkspaceSnapshot.id == submission.snapshot_id
                )
            )
            if submission.snapshot_id
            else None
        )
        evaluation = await evaluate_in_clean_sandbox(
            runtime=active_runtime,
            submission=submission,
            challenge=challenge,
            test_cases=test_cases,
            skill_names=skill_names,
            snapshot=snapshot,
            image_override=eval_image,
            oci_runtime=os.getenv("SKILLPROOF_OCI_RUNTIME") or None,
        )

        for item in evaluation["results"]:
            db.add(
                SubmissionResult(
                    submission_id=submission.id,
                    test_case_id=item["test_case_id"],
                    status=item["status"],
                    actual_output=item["actual_output"],
                    execution_time=item["execution_time"],
                    memory_used=item["memory_used"],
                    error_message=item["error_message"],
                )
            )

        submission.total_tests = evaluation["total_tests"]
        submission.passed_tests = evaluation["passed_tests"]
        submission.score = evaluation["score"]
        submission.verdict = evaluation["verdict"]
        submission.execution_time = evaluation["execution_time"]
        submission.memory_used = evaluation["memory_used"]

        # 7. Generate Evidence Report in the same transaction (only after results exist)
        report = await generate_evidence_report(
            db=db,
            submission_id=submission.id,
            user_id=submission.user_id,
            challenge_id=submission.challenge_id,
            passed_test_cases=evaluation["passed_tests"],
            total_test_cases=evaluation["total_tests"],
            execution_time=evaluation["execution_time"],
            memory_used=float(evaluation["memory_used"]),
            skills_demonstrated=evaluation["skills_demonstrated"],
            weakness_indicators=evaluation["weakness_indicators"],
            commit=False,
        )

        # 8. Mark submission COMPLETED and update UserSkill evidence atomically
        now_utc = datetime.now(timezone.utc)
        submission.status = SubmissionStatus.COMPLETED
        submission.completed_at = now_utc
        await db.flush()

        await _refresh_user_skills(
            db=db,
            user_id=submission.user_id,
            challenge_id=submission.challenge_id,
            evaluated_at=now_utc,
        )

        await record_execution_audit(
            db=db,
            action="EVALUATE",
            user_id=submission.user_id,
            workspace_id=submission.workspace_id,
            command_redacted=f"submission={submission.id} verdict={submission.verdict.value}",
            exit_code=0 if submission.verdict == SubmissionVerdict.PASSED else 1,
            duration_ms=int((evaluation.get("execution_time") or 0) * 1000),
        )

        await db.commit()

        return {
            "submission_id": str(submission.id),
            "status": submission.status.value,
            "verdict": submission.verdict.value,
            "passed_tests": submission.passed_tests,
            "total_tests": submission.total_tests,
            "score": submission.score,
            "report_id": report.id,
        }
    except Exception:
        await db.rollback()
        submission.status = SubmissionStatus.SYSTEM_ERROR
        await db.commit()
        raise


async def _refresh_user_skills(
    db: AsyncSession,
    user_id: UUID,
    challenge_id: UUID,
    evaluated_at: datetime,
) -> None:
    """Upsert UserSkill evidence metrics from completed submissions."""
    skill_links = (
        await db.execute(
            select(ChallengeSkill.skill_id, ChallengeSkill.weight).where(
                ChallengeSkill.challenge_id == challenge_id
            )
        )
    ).all()

    for skill_id, _weight in skill_links:
        attempted = (
            await db.scalar(
                select(func.count(distinct(Submission.challenge_id)))
                .join(
                    ChallengeSkill,
                    ChallengeSkill.challenge_id == Submission.challenge_id,
                )
                .where(
                    Submission.user_id == user_id,
                    ChallengeSkill.skill_id == skill_id,
                )
            )
        ) or 0

        passed = (
            await db.scalar(
                select(func.count(distinct(Submission.challenge_id)))
                .join(
                    ChallengeSkill,
                    ChallengeSkill.challenge_id == Submission.challenge_id,
                )
                .where(
                    Submission.user_id == user_id,
                    ChallengeSkill.skill_id == skill_id,
                    Submission.verdict == SubmissionVerdict.PASSED,
                )
            )
        ) or 0

        confidence = min(1.0, passed / 3.0)
        proficiency = (
            round((passed / attempted) * 100.0 * confidence, 2)
            if attempted > 0
            else 0.0
        )

        stmt = (
            pg_insert(UserSkill)
            .values(
                user_id=user_id,
                skill_id=skill_id,
                proficiency_score=proficiency,
                challenges_attempted=attempted,
                challenges_passed=passed,
                last_evaluated_at=evaluated_at,
            )
            .on_conflict_do_update(
                constraint="uq_user_skill",
                set_={
                    "proficiency_score": proficiency,
                    "challenges_attempted": attempted,
                    "challenges_passed": passed,
                    "last_evaluated_at": evaluated_at,
                },
            )
        )
        await db.execute(stmt)
