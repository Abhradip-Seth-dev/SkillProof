import asyncio
import json
import os
import re
from pathlib import Path

from sqlalchemy import select

from app.db.connection import asyncSessionlocal
from app.models.models import (
    Challenge,
    ChallengeSkill,
    Difficulty,
    Skill,
    TestCase,
    user as User,
)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


async def seed() -> None:
    admin_clerk_user_id = os.getenv("SKILLPROOF_SEED_ADMIN_CLERK_USER_ID")
    if not admin_clerk_user_id:
        raise RuntimeError(
            "Set SKILLPROOF_SEED_ADMIN_CLERK_USER_ID to the Clerk user ID "
            "of an existing local user whose role is ADMIN."
        )

    data_file = Path(__file__).resolve().parents[1] / "seed_data" / "challenges.json"
    challenges_data = json.loads(data_file.read_text(encoding="utf-8"))

    async with asyncSessionlocal() as db:
        admin = await db.scalar(
            select(User).where(
                User.clerk_user_id == admin_clerk_user_id,
                User.role == "ADMIN",
                User.is_active.is_(True),
            )
        )
        if admin is None:
            raise RuntimeError(
                "No active ADMIN user matched SKILLPROOF_SEED_ADMIN_CLERK_USER_ID. "
                "Create/promote the admin user first; this script will not elevate accounts."
            )

        skill_by_name: dict[str, Skill] = {}
        all_skill_names = sorted(
            {name for item in challenges_data for name in item["skills"]}
        )

        for skill_name in all_skill_names:
            skill_slug = slugify(skill_name)
            skill = await db.scalar(select(Skill).where(Skill.slug == skill_slug))
            if skill is None:
                skill = Skill(
                    name=skill_name,
                    slug=skill_slug,
                    description=f"Problem-solving skill: {skill_name}.",
                    category="Computer Science",
                )
                db.add(skill)
                await db.flush()
            skill_by_name[skill_name] = skill

        created = 0
        skipped = 0

        for item in challenges_data:
            existing = await db.scalar(
                select(Challenge).where(Challenge.slug == item["slug"])
            )
            if existing is not None:
                skipped += 1
                continue

            challenge = Challenge(
                title=item["title"],
                slug=item["slug"],
                description=item["description"],
                difficulty=Difficulty[item["difficulty"]],
                constraints=item["constraints"],
                input_format=item["input_format"],
                output_format=item["output_format"],
                explanation=item["explanation"],
                created_by=admin.id,
                is_published=False,  # Review test coverage before publishing.
                time_limit=item["time_limit"],
                memory_limit=item["memory_limit"],
            )
            db.add(challenge)
            await db.flush()

            for skill_name in item["skills"]:
                db.add(
                    ChallengeSkill(
                        challenge_id=challenge.id,
                        skill_id=skill_by_name[skill_name].id,
                        weight=1.0,
                    )
                )

            for case in item["test_cases"]:
                db.add(
                    TestCase(
                        challenge_id=challenge.id,
                        input_data=case["input_data"],
                        expected_output=case["expected_output"],
                        is_hidden=case["is_hidden"],
                        points=case["points"],
                        sequence=case["sequence"],
                    )
                )

            created += 1

        await db.commit()

    print(f"Seed finished. Created: {created}; skipped existing slugs: {skipped}.")
    print("All seeded challenges remain unpublished (is_published=False).")


if __name__ == "__main__":
    asyncio.run(seed())
