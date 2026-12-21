import argparse
import asyncio
import json
import os
from pathlib import Path

from sqlalchemy import delete, func, select

from app.db.connection import asyncSessionlocal, async_engine
from app.models.models import (
    Challenge,
    ChallengeSkill,
    Difficulty,
    ExecutionMode,
    Skill,
    TestCase,
    user as User,
)


def _format_description(item: dict) -> str:
    parts = [
        f"### Context\n{item['real_world_context']}",
        f"### Problem\n{item['problem_statement']}",
        f"### Developer Task\n{item['expected_developer_task']}",
        "### Technical Requirements\n"
        + "\n".join(f"- {r}" for r in item["technical_requirements"]),
        "### Functional Requirements\n"
        + "\n".join(f"- {r}" for r in item["functional_requirements"]),
        "### Acceptance Criteria\n"
        + "\n".join(f"- {r}" for r in item["acceptance_criteria"]),
    ]
    return "\n\n".join(parts)


async def seed_real_world(replace_existing: bool = False, publish: bool = False) -> None:
    admin_clerk_user_id = os.getenv("SKILLPROOF_SEED_ADMIN_CLERK_USER_ID")
    if not admin_clerk_user_id:
        raise RuntimeError(
            "Set SKILLPROOF_SEED_ADMIN_CLERK_USER_ID to an active ADMIN user's Clerk ID."
        )

    data_file = (
        Path(__file__).resolve().parents[2]
        / "skillproof_100_real_world_challenges.json"
    )
    payload = json.loads(data_file.read_text(encoding="utf-8"))
    challenges_data = payload["challenges"]

    async with asyncSessionlocal() as db:
        admin = await db.scalar(
            select(User).where(
                User.clerk_user_id == admin_clerk_user_id,
                User.role == "ADMIN",
                User.is_active.is_(True),
            )
        )
        if admin is None:
            raise RuntimeError("No active ADMIN user matched SKILLPROOF_SEED_ADMIN_CLERK_USER_ID.")

        if replace_existing:
            await db.execute(delete(Challenge))
            await db.execute(delete(Skill))
            await db.flush()

        skill_by_slug: dict[str, Skill] = {}
        for item in challenges_data:
            for sk in item["skills"]:
                slug = sk["slug"]
                if slug not in skill_by_slug:
                    existing_sk = await db.scalar(select(Skill).where(Skill.slug == slug))
                    if existing_sk is None:
                        existing_sk = Skill(
                            name=sk["name"],
                            slug=slug,
                            description=f"Practical engineering skill: {sk['name']}.",
                            category=item["category"],
                        )
                        db.add(existing_sk)
                        await db.flush()
                    skill_by_slug[slug] = existing_sk

        created = 0
        skipped = 0

        for item in challenges_data:
            existing = await db.scalar(
                select(Challenge).where(Challenge.slug == item["slug"])
            )
            if existing is not None:
                skipped += 1
                continue

            contract_json = json.dumps(item["api_or_io_contract"], indent=2)
            challenge = Challenge(
                title=item["title"],
                slug=item["slug"],
                description=_format_description(item),
                difficulty=Difficulty[item["difficulty"]],
                category=item["category"],
                execution_mode=ExecutionMode[item["execution_mode"]],
                estimated_time_minutes=item["estimated_time_minutes"],
                required_execution_environment=item["required_execution_environment"],
                starter_structure=item["starter_structure"],
                evaluation_rubric=item["evaluation_rubric"],
                sample_data_and_config=item["sample_data_and_config"],
                constraints="\n".join(f"- {c}" for c in item["constraints_and_edge_cases"]),
                input_format=f"Contract:\n{contract_json}",
                output_format="\n".join(f"- {c}" for c in item["acceptance_criteria"]),
                explanation="Common pitfalls:\n"
                + "\n".join(f"- {f}" for f in item["common_failure_cases"]),
                created_by=admin.id,
                is_published=publish,
                time_limit=5000,
                memory_limit=262144,
            )
            db.add(challenge)
            await db.flush()

            for sk in item["skills"]:
                db.add(
                    ChallengeSkill(
                        challenge_id=challenge.id,
                        skill_id=skill_by_slug[sk["slug"]].id,
                        weight=float(sk["weight"]),
                    )
                )

            for seq, ex in enumerate(item.get("public_examples", [])):
                db.add(
                    TestCase(
                        challenge_id=challenge.id,
                        input_data=str(ex.get("input", "")),
                        expected_output=str(ex.get("output", "")),
                        is_hidden=False,
                        points=10,
                        sequence=seq,
                    )
                )

            created += 1

        await db.commit()

        total_c = await db.scalar(select(func.count()).select_from(Challenge))
        total_s = await db.scalar(select(func.count()).select_from(Skill))
        total_tc = await db.scalar(select(func.count()).select_from(TestCase))

    await async_engine.dispose()
    print(
        f"Real-world seed complete. Created={created}, Skipped={skipped}. "
        f"DB totals -> challenges={total_c}, skills={total_s}, test_cases={total_tc}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replace-existing", action="store_true")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    asyncio.run(seed_real_world(replace_existing=args.replace_existing, publish=args.publish))
