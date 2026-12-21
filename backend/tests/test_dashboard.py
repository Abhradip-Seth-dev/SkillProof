import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    Difficulty,
    Submission,
    SubmissionStatus,
    SubmissionVerdict,
    user as User,
)
from app.services.auth.clerk import require_auth
from app.services.evidence_reports.evidence_reports import generate_evidence_report
from main import app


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


@pytest.mark.asyncio
async def test_dashboard_requires_authentication():
    app.dependency_overrides.clear()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.get("/dashboard/me")

    assert res.status_code == 401


@pytest.mark.asyncio
async def test_dashboard_empty_state(db_session):
    suffix = uuid.uuid4().hex[:8]
    dev = User(
        clerk_user_id=f"clerk_empty_{suffix}",
        email=f"empty_{suffix}@example.com",
        role="candidate",
        is_active=True,
    )
    db_session.add(dev)
    await db_session.commit()

    _auth_as(dev.clerk_user_id)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            res = await client.get("/dashboard/me")

        assert res.status_code == 200
        assert res.json() == {
            "total_challenges_attempted": 0,
            "solved_challenges": 0,
            "total_submissions": 0,
            "overall_test_pass_rate": 0.0,
            "skills_demonstrated": [],
            "recent_submissions": [],
        }
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(dev)
        await db_session.commit()


@pytest.mark.asyncio
async def test_dashboard_aggregates_user_progress(db_session):
    suffix = uuid.uuid4().hex[:8]
    dev = User(
        clerk_user_id=f"clerk_dash_{suffix}",
        email=f"dash_{suffix}@example.com",
        role="candidate",
        is_active=True,
    )
    other = User(
        clerk_user_id=f"clerk_other_{suffix}",
        email=f"other_{suffix}@example.com",
        role="candidate",
        is_active=True,
    )
    db_session.add_all([dev, other])
    await db_session.flush()

    c1 = Challenge(
        title="Two Sum",
        slug=f"two-sum-{suffix}",
        description="desc",
        difficulty=Difficulty.EASY,
        created_by=dev.id,
        is_published=True,
    )
    c2 = Challenge(
        title="LRU Cache",
        slug=f"lru-cache-{suffix}",
        description="desc",
        difficulty=Difficulty.MEDIUM,
        created_by=dev.id,
        is_published=True,
    )
    db_session.add_all([c1, c2])
    await db_session.flush()

    # dev: 2 submissions on c1 (1 failed, 1 passed), 1 failed on c2 -> 3 total, 2 attempted, 1 solved
    s1 = Submission(
        user_id=dev.id,
        challenge_id=c1.id,
        language="python",
        source_code="a",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.WRONG_ANSWER,
        passed_tests=1,
        total_tests=2,
        score=50.0,
    )
    s2 = Submission(
        user_id=dev.id,
        challenge_id=c1.id,
        language="python",
        source_code="b",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.PASSED,
        passed_tests=2,
        total_tests=2,
        score=100.0,
    )
    s3 = Submission(
        user_id=dev.id,
        challenge_id=c2.id,
        language="cpp",
        source_code="c",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.WRONG_ANSWER,
        passed_tests=1,
        total_tests=4,
        score=25.0,
    )
    # other user's submission should not leak into dev's dashboard
    s_other = Submission(
        user_id=other.id,
        challenge_id=c2.id,
        language="python",
        source_code="d",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.PASSED,
        passed_tests=4,
        total_tests=4,
        score=100.0,
    )
    db_session.add_all([s1, s2, s3, s_other])
    await db_session.flush()

    await generate_evidence_report(
        db=db_session,
        submission_id=s2.id,
        user_id=dev.id,
        challenge_id=c1.id,
        passed_test_cases=2,
        total_test_cases=2,
        execution_time=0.02,
        memory_used=1024.0,
        skills_demonstrated=["Arrays", "Python"],
        weakness_indicators=[],
        commit=False,
    )
    await generate_evidence_report(
        db=db_session,
        submission_id=s3.id,
        user_id=dev.id,
        challenge_id=c2.id,
        passed_test_cases=1,
        total_test_cases=4,
        execution_time=0.05,
        memory_used=2048.0,
        skills_demonstrated=["Python", "Algorithms"],
        weakness_indicators=["System Design"],
        commit=False,
    )
    await generate_evidence_report(
        db=db_session,
        submission_id=s_other.id,
        user_id=other.id,
        challenge_id=c2.id,
        passed_test_cases=4,
        total_test_cases=4,
        execution_time=0.01,
        memory_used=1024.0,
        skills_demonstrated=["Go"],
        weakness_indicators=[],
        commit=False,
    )
    await db_session.commit()

    _auth_as(dev.clerk_user_id)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            res = await client.get("/dashboard/me")

        assert res.status_code == 200
        data = res.json()
        assert data["total_challenges_attempted"] == 2
        assert data["solved_challenges"] == 1
        assert data["total_submissions"] == 3
        # (1 + 2 + 1) / (2 + 2 + 4) = 4 / 8 = 50.0%
        assert data["overall_test_pass_rate"] == 50.0
        assert data["skills_demonstrated"] == ["Algorithms", "Arrays", "Python"]
        assert len(data["recent_submissions"]) == 3
        assert {r["challenge_title"] for r in data["recent_submissions"]} == {
            "Two Sum",
            "LRU Cache",
        }
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(c1)
        await db_session.delete(c2)
        await db_session.delete(dev)
        await db_session.delete(other)
        await db_session.commit()
