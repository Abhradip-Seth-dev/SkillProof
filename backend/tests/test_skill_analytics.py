import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    ChallengeSkill,
    Difficulty,
    Skill,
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
async def test_skill_analytics_requires_authentication():
    app.dependency_overrides.clear()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        res = await client.get("/analytics/skills")

    assert res.status_code == 401


@pytest.mark.asyncio
async def test_skill_analytics_metrics_trend_and_insufficient_data(db_session):
    suffix = uuid.uuid4().hex[:8]
    dev = User(
        clerk_user_id=f"clerk_ana_{suffix}",
        email=f"ana_{suffix}@example.com",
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

    s_py = Skill(name=f"Python-{suffix}", slug=f"py-{suffix}")
    s_sql = Skill(name=f"SQL-{suffix}", slug=f"sql-{suffix}")
    db_session.add_all([s_py, s_sql])
    await db_session.flush()

    c1 = Challenge(
        title="Py Challenge 1",
        slug=f"py-1-{suffix}",
        description="d",
        difficulty=Difficulty.EASY,
        created_by=dev.id,
        is_published=True,
    )
    c2 = Challenge(
        title="SQL Challenge 1",
        slug=f"sql-1-{suffix}",
        description="d",
        difficulty=Difficulty.MEDIUM,
        created_by=dev.id,
        is_published=True,
    )
    db_session.add_all([c1, c2])
    await db_session.flush()

    db_session.add_all(
        [
            ChallengeSkill(challenge_id=c1.id, skill_id=s_py.id),
            ChallengeSkill(challenge_id=c2.id, skill_id=s_sql.id),
        ]
    )

    t1 = datetime.now(timezone.utc) - timedelta(hours=2)
    t2 = datetime.now(timezone.utc) - timedelta(hours=1)

    # Improving trend on Python: 50% -> 100%
    sub_py_1 = Submission(
        user_id=dev.id,
        challenge_id=c1.id,
        language="python",
        source_code="a",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.WRONG_ANSWER,
        passed_tests=1,
        total_tests=2,
        score=50.0,
        execution_time=0.2,
        memory_used=1000,
        submitted_at=t1,
    )
    sub_py_2 = Submission(
        user_id=dev.id,
        challenge_id=c1.id,
        language="python",
        source_code="b",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.PASSED,
        passed_tests=2,
        total_tests=2,
        score=100.0,
        execution_time=0.1,
        memory_used=2000,
        submitted_at=t2,
        completed_at=t2,
    )
    # Insufficient data on SQL: queued, no evaluated test cases yet
    sub_sql_queued = Submission(
        user_id=dev.id,
        challenge_id=c2.id,
        language="python",
        source_code="c",
        status=SubmissionStatus.QUEUED,
        submitted_at=t2,
    )
    # Other user's submission must not affect dev's analytics
    sub_other = Submission(
        user_id=other.id,
        challenge_id=c2.id,
        language="python",
        source_code="d",
        status=SubmissionStatus.COMPLETED,
        verdict=SubmissionVerdict.PASSED,
        passed_tests=5,
        total_tests=5,
        score=100.0,
    )
    db_session.add_all([sub_py_1, sub_py_2, sub_sql_queued, sub_other])
    await db_session.flush()

    await generate_evidence_report(
        db=db_session,
        submission_id=sub_py_2.id,
        user_id=dev.id,
        challenge_id=c1.id,
        passed_test_cases=2,
        total_test_cases=2,
        execution_time=0.1,
        memory_used=2000.0,
        skills_demonstrated=[s_py.name],
        weakness_indicators=[],
        commit=False,
    )
    await db_session.commit()

    _auth_as(dev.clerk_user_id)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            res = await client.get("/analytics/skills")

        assert res.status_code == 200
        by_skill = {item["skill_name"]: item for item in res.json()["skills"]}

        py_stats = by_skill[s_py.name]
        assert py_stats["challenges_attempted"] == 1
        assert py_stats["challenges_solved"] == 1
        assert py_stats["test_case_pass_rate"] == 75.0
        assert py_stats["average_execution_time"] == 0.15
        assert py_stats["average_memory_used"] == 1500.0
        assert py_stats["recent_trend"] == "improving"
        assert py_stats["last_demonstrated_at"] is not None
        assert py_stats["has_sufficient_data"] is True

        sql_stats = by_skill[s_sql.name]
        assert sql_stats["challenges_attempted"] == 1
        assert sql_stats["challenges_solved"] == 0
        assert sql_stats["test_case_pass_rate"] is None
        assert sql_stats["average_execution_time"] is None
        assert sql_stats["average_memory_used"] is None
        assert sql_stats["recent_trend"] == "insufficient_data"
        assert sql_stats["last_demonstrated_at"] is None
        assert sql_stats["has_sufficient_data"] is False
    finally:
        app.dependency_overrides.clear()
        await db_session.delete(c1)
        await db_session.delete(c2)
        await db_session.delete(s_py)
        await db_session.delete(s_sql)
        await db_session.delete(dev)
        await db_session.delete(other)
        await db_session.commit()
