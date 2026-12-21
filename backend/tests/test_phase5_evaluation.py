import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    ChallengeSkill,
    Difficulty,
    EvidenceReport,
    Skill,
    Submission,
    SubmissionResult,
    SubmissionResultStatus,
    SubmissionStatus,
    SubmissionVerdict,
    TestCase,
    UserSkill,
    WorkspaceSnapshot,
    user as User,
)
from app.routers.workspaces import get_orchestrator
from app.sandbox.docker_runtime import DockerSandboxRuntime
from app.services.auth.clerk import require_auth
from app.services.evaluation_service.evaluation_service import process_submission
from app.workspaces.orchestrator import WorkspaceOrchestrator
from app.workspaces.snapshots import UnsafeSnapshotError, safe_extract_snapshot
from app.workspaces.templates import TemplateRegistry
from main import app
from tests.test_phase1_sandbox import FakeRuntime


@pytest_asyncio.fixture
async def db_session():
    async with asyncSessionlocal() as session:
        yield session
    await async_engine.dispose()


def _auth_as(clerk_user_id: str):
    app.dependency_overrides[require_auth] = lambda: SimpleNamespace(
        is_signed_in=True,
        payload={"sub": clerk_user_id},
    )


def test_safe_extract_snapshot_blocks_zip_slip_and_zip_bomb(tmp_path: Path):
    # 1. Zip-slip
    slip_zip = tmp_path / "slip.zip"
    with zipfile.ZipFile(slip_zip, "w") as zf:
        zf.writestr("../../evil.txt", "pwned")
    with pytest.raises(UnsafeSnapshotError):
        safe_extract_snapshot(slip_zip, tmp_path / "out_slip")

    # 2. Zip-bomb / byte limit
    bomb_zip = tmp_path / "bomb.zip"
    with zipfile.ZipFile(bomb_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.txt", "A" * 10_000)
    with pytest.raises(UnsafeSnapshotError):
        safe_extract_snapshot(bomb_zip, tmp_path / "out_bomb", max_bytes=1024)


@pytest.mark.asyncio
async def test_workspace_submit_snapshot_and_clean_container_eval(
    db_session, tmp_path: Path, monkeypatch
):
    suffix = uuid.uuid4().hex[:8]
    monkeypatch.setenv("SKILLPROOF_SNAPSHOTS_DIR", str(tmp_path / "snapshots"))

    dev = User(clerk_user_id=f"p5_dev_{suffix}", email=f"p5_{suffix}@example.com")
    db_session.add(dev)
    await db_session.flush()

    skill = Skill(name=f"Shell-{suffix}", slug=f"shell-{suffix}")
    db_session.add(skill)
    await db_session.flush()

    challenge = Challenge(
        title=f"Phase 5 Eval {suffix}",
        slug=f"p5-eval-{suffix}",
        description="Echo trimmed input",
        difficulty=Difficulty.EASY,
        created_by=dev.id,
        is_published=True,
        time_limit=5000,
    )
    db_session.add(challenge)
    await db_session.flush()

    db_session.add(ChallengeSkill(challenge_id=challenge.id, skill_id=skill.id))
    tc1 = TestCase(
        challenge_id=challenge.id,
        input_data="hello",
        expected_output="hello",
        is_hidden=False,
        points=10,
        sequence=1,
    )
    tc2 = TestCase(
        challenge_id=challenge.id,
        input_data="world",
        expected_output="EXPECTED_MISMATCH",
        is_hidden=True,
        points=10,
        sequence=2,
    )
    db_session.add_all([tc1, tc2])
    await db_session.commit()

    orchestrator = WorkspaceOrchestrator(
        runtime=FakeRuntime(),
        templates=TemplateRegistry(),
        base_workspace_dir=tmp_path / "workspaces",
        max_concurrent_workspaces=4,
    )
    app.dependency_overrides[get_orchestrator] = lambda: orchestrator
    _auth_as(dev.clerk_user_id)

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            ws_res = await client.post(
                "/api/v1/workspaces/",
                json={"challenge_id": str(challenge.id), "template_id": "python-fastapi"},
            )
            assert ws_res.status_code == 201
            ws_id = ws_res.json()["id"]

            # Write a real script inside workspace that echoes stdin
            put_res = await client.put(
                f"/api/v1/workspaces/{ws_id}/files/content",
                json={"path": "run_test.sh", "content": "#!/bin/sh\ncat\n"},
            )
            assert put_res.status_code == 200

            sub_res = await client.post(f"/api/v1/workspaces/{ws_id}/submit")
            assert sub_res.status_code == 202
            sub_id = uuid.UUID(sub_res.json()["id"])

        # Verify snapshot persisted on disk and in DB
        sub_row = await db_session.scalar(
            select(Submission).where(Submission.id == sub_id)
        )
        assert sub_row is not None and sub_row.snapshot_id is not None
        snap = await db_session.scalar(
            select(WorkspaceSnapshot).where(WorkspaceSnapshot.id == sub_row.snapshot_id)
        )
        assert snap is not None and Path(snap.archive_path).exists()

        # Run REAL clean-container evaluation via DockerSandboxRuntime
        eval_summary = await process_submission(
            db=db_session,
            submission_id=sub_id,
            runtime=DockerSandboxRuntime(),
            eval_image="postgres:17-alpine",
        )
        assert eval_summary["status"] == "COMPLETED"
        assert eval_summary["verdict"] == "WRONG_ANSWER"
        assert eval_summary["passed_tests"] == 1
        assert eval_summary["total_tests"] == 2
        assert eval_summary["score"] == 50.0

        results = (
            await db_session.scalars(
                select(SubmissionResult).where(SubmissionResult.submission_id == sub_id)
            )
        ).all()
        assert len(results) == 2
        statuses = {r.test_case_id: r.status for r in results}
        assert statuses[tc1.id] == SubmissionResultStatus.PASSED
        assert statuses[tc2.id] == SubmissionResultStatus.FAILED

        report = await db_session.scalar(
            select(EvidenceReport).where(EvidenceReport.submission_id == sub_id)
        )
        assert report is not None and report.passed_test_cases == 1

        user_skill = await db_session.scalar(
            select(UserSkill).where(
                UserSkill.user_id == dev.id,
                UserSkill.skill_id == skill.id,
            )
        )
        assert user_skill is not None
        assert user_skill.challenges_attempted == 1
        assert user_skill.challenges_passed == 0
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(challenge)
        await db_session.delete(skill)
        await db_session.delete(dev)
        await db_session.commit()
