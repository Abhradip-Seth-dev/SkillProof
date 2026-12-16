from typing import Annotated

from clerk_backend_api.security.types import RequestState
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connection import get_db
from app.models.models import user as User
from app.services.auth.clerk import require_auth

router = APIRouter(prefix="/api", tags=["Users"])


@router.get("/me")
def get_current_user(
    auth: Annotated[RequestState, Depends(require_auth)],
):
    return {
        "message": "Authenticated successfully",
        "user_id": auth.payload["sub"],
        "session_id": auth.payload.get("sid"),
    }


@router.post("/webhooks/clerk")
async def clerk_webhooks(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    payload = await request.json()
    event_type = payload.get("type")

    if event_type == "user.created":
        clerk_user_id = payload["data"]["id"]
        email = payload["data"]["email_addresses"][0]["email_address"]

        existing = await db.scalar(
            select(User).where(User.clerk_user_id == clerk_user_id)
        )
        if not existing:
            db.add(User(clerk_user_id=clerk_user_id, email=email))
            await db.commit()
    elif event_type == "user.updated":
        clerk_user_id = payload["data"]["id"]
        email = payload["data"]["email_addresses"][0]["email_address"]

        await db.execute(
            update(User)
            .where(User.clerk_user_id == clerk_user_id)
            .values(email=email)
        )
        await db.commit()

    return {"status": "ok"}
