import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    ChallengeSkill,
    Difficulty,
    EvidenceReport,
    Skill,
    Submission,
    SubmissionStatus,
    TestCase,
    user as User,
)
from app.services.auth.clerk import require_auth
from app.services.evaluation_service.evaluation_service import process_submission
from app.services.evidence_reports.evidence_reports import generate_evidence_report
from main import app
from tests.test_phase1_sandbox import FakeRuntime


@pytest_asyncio.fixture
async def db_session():
    async with asyncSessionlocal() as session:
        yield session
    await async_engine.dispose()


@pytest_asyncio.fixture
async def seeded_data(db_session):
    suffix = uuid.uuid4().hex[:8]
    dev1 = User(
        clerk_user_id=f"clerk_dev1_{suffix}",
        email=f"dev1_{suffix}@example.com",
        role="candidate",
        is_active=True,
    )
    dev2 = User(
        clerk_user_id=f"clerk_dev2_{suffix}",
        email=f"dev2_{suffix}@example.com",
        role="candidate",
        is_active=True,
    )
    db_session.add_all([dev1, dev2])
    await db_session.flush()

    skill = Skill(
        name=f"Python-{suffix}",
        slug=f"python-{suffix}",
    )
    db_session.add(skill)
    await db_session.flush()

    challenge = Challenge(
        title=f"Challenge {suffix}",
        slug=f"challenge-{suffix}",
        description="Test problem",
        difficulty=Difficulty.EASY,
        created_by=dev1.id,
        is_published=True,
    )
    db_session.add(challenge)
    await db_session.flush()

    db_session.add(ChallengeSkill(challenge_id=challenge.id, skill_id=skill.id))
    test_case = TestCase(
        challenge_id=challenge.id,
        input_data="1 2",
        expected_output="3",
        sequence=1,
    )
    db_session.add(test_case)

    sub1 = Submission(
        user_id=dev1.id,
        challenge_id=challenge.id,
        language="python",
        source_code="print(3)",
        status=SubmissionStatus.COMPLETED,
    )
    sub2 = Submission(
        user_id=dev1.id,
        challenge_id=challenge.id,
        language="python",
        source_code="print(3)",
        status=SubmissionStatus.COMPLETED,
    )
    sub3 = Submission(
        user_id=dev2.id,
        challenge_id=challenge.id,
        language="python",
        source_code="print(3)",
        status=SubmissionStatus.COMPLETED,
    )
    queued_sub = Submission(
        user_id=dev1.id,
        challenge_id=challenge.id,
        language="python",
        source_code="print(3)",
        status=SubmissionStatus.QUEUED,
    )
    db_session.add_all([sub1, sub2, sub3, queued_sub])
    await db_session.flush()

    report1 = await generate_evidence_report(
        db=db_session,
        submission_id=sub1.id,
        user_id=dev1.id,
        challenge_id=challenge.id,
        passed_test_cases=1,
        total_test_cases=2,
        execution_time=0.05,
        memory_used=1024.0,
        skills_demonstrated=[],
        weakness_indicators=[skill.name],
    )
    report2 = await generate_evidence_report(
        db=db_session,
        submission_id=sub2.id,
        user_id=dev1.id,
        challenge_id=challenge.id,
        passed_test_cases=2,
        total_test_cases=2,
        execution_time=0.04,
        memory_used=1024.0,
        skills_demonstrated=[skill.name],
        weakness_indicators=[],
    )
    other_report = await generate_evidence_report(
        db=db_session,
        submission_id=sub3.id,
        user_id=dev2.id,
        challenge_id=challenge.id,
        passed_test_cases=1,
        total_test_cases=1,
        execution_time=0.03,
        memory_used=1024.0,
        skills_demonstrated=[skill.name],
        weakness_indicators=[],
    )

    yield {
        "dev1": dev1,
        "dev2": dev2,
        "skill": skill,
        "challenge": challenge,
        "report1": report1,
        "report2": report2,
        "other_report": other_report,
        "queued_sub": queued_sub,
    }

    app.dependency_overrides.clear()
    await db_session.rollback()
    await db_session.delete(challenge)
    await db_session.delete(skill)
    await db_session.delete(dev1)
    await db_session.delete(dev2)
    await db_session.commit()


def _auth_as(clerk_user_id: str):
    app.dependency_overrides[require_auth] = lambda: SimpleNamespace(
        is_signed_in=True,
        payload={"sub": clerk_user_id},
    )


@pytest.mark.asyncio
async def test_unauthenticated_requests_are_rejected():
    app.dependency_overrides.clear()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res_list = await client.get("/evidence-reports/me")
        res_detail = await client.get("/evidence-reports/1")

    assert res_list.status_code == 401
    assert res_detail.status_code == 401


@pytest.mark.asyncio
async def test_authenticated_developer_can_retrieve_their_reports(seeded_data):
    dev1 = seeded_data["dev1"]
    report1 = seeded_data["report1"]
    report2 = seeded_data["report2"]
    _auth_as(dev1.clerk_user_id)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res_list = await client.get("/evidence-reports/me")
        res_detail = await client.get(f"/evidence-reports/{report1.id}")

    assert res_list.status_code == 200
    items = res_list.json()
    assert {item["id"] for item in items} == {report1.id, report2.id}

    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["id"] == report1.id
    assert detail["user_id"] == str(dev1.id)
    assert detail["passed_test_cases"] == 1
    assert detail["total_test_cases"] == 2


@pytest.mark.asyncio
async def test_developer_cannot_access_another_users_report(seeded_data):
    dev1 = seeded_data["dev1"]
    other_report = seeded_data["other_report"]
    _auth_as(dev1.clerk_user_id)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.get(f"/evidence-reports/{other_report.id}")

    assert res.status_code == 404


@pytest.mark.asyncio
async def test_non_existent_report_returns_404(seeded_data):
    dev1 = seeded_data["dev1"]
    _auth_as(dev1.clerk_user_id)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.get("/evidence-reports/999999999")

    assert res.status_code == 404


@pytest.mark.asyncio
async def test_reports_sorted_newest_first_and_paginated(seeded_data):
    dev1 = seeded_data["dev1"]
    report1 = seeded_data["report1"]
    report2 = seeded_data["report2"]
    _auth_as(dev1.clerk_user_id)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res_all = await client.get("/evidence-reports/me?skip=0&limit=10")
        res_page1 = await client.get("/evidence-reports/me?skip=0&limit=1")
        res_page2 = await client.get("/evidence-reports/me?skip=1&limit=1")
        res_empty = await client.get("/evidence-reports/me?skip=2&limit=10")

    assert res_all.status_code == 200
    assert [r["id"] for r in res_all.json()] == [report2.id, report1.id]

    assert res_page1.status_code == 200
    assert [r["id"] for r in res_page1.json()] == [report2.id]

    assert res_page2.status_code == 200
    assert [r["id"] for r in res_page2.json()] == [report1.id]

    assert res_empty.status_code == 200
    assert res_empty.json() == []


@pytest.mark.asyncio
async def test_evaluation_completion_generates_evidence_report(
    db_session, seeded_data
):
    queued_sub = seeded_data["queued_sub"]

    result = await process_submission(
        db=db_session,
        submission_id=queued_sub.id,
        runtime=FakeRuntime(),
    )
    assert result is not None
    assert result["status"] == "COMPLETED"

    refreshed_sub = await db_session.scalar(
        select(Submission).where(Submission.id == queued_sub.id)
    )
    assert refreshed_sub.status == SubmissionStatus.COMPLETED
    assert refreshed_sub.completed_at is not None

    report = await db_session.scalar(
        select(EvidenceReport).where(EvidenceReport.submission_id == queued_sub.id)
    )
    assert report is not None
    assert report.id == result["report_id"]
    assert report.user_id == seeded_data["dev1"].id
    assert report.passed_test_cases == 0
    assert report.total_test_cases == 1


@pytest.mark.asyncio
async def test_duplicate_report_generation_is_prevented(db_session, seeded_data):
    queued_sub = seeded_data["queued_sub"]
    dev1 = seeded_data["dev1"]
    challenge = seeded_data["challenge"]

    first = await process_submission(
        db=db_session,
        submission_id=queued_sub.id,
        runtime=FakeRuntime(),
    )
    assert first is not None

    # Re-processing the same submission is skipped
    second = await process_submission(
        db=db_session,
        submission_id=queued_sub.id,
        runtime=FakeRuntime(),
    )
    assert second is None

    count = await db_session.scalar(
        select(func.count())
        .select_from(EvidenceReport)
        .where(EvidenceReport.submission_id == queued_sub.id)
    )
    assert count == 1

    # Direct duplicate insertion violates unique constraint on submission_id
    with pytest.raises(IntegrityError):
        await generate_evidence_report(
            db=db_session,
            submission_id=queued_sub.id,
            user_id=dev1.id,
            challenge_id=challenge.id,
            passed_test_cases=1,
            total_test_cases=1,
            execution_time=0.01,
            memory_used=1024.0,
            skills_demonstrated=[],
            weakness_indicators=[],
        )
    await db_session.rollback()
