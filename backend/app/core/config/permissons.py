from typing import Annotated

from clerk_backend_api.security.types import RequestState
from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.connection import get_db
from app.models.models import user as User
from app.services.auth.clerk import require_auth


async def get_current_db_user(
    auth: Annotated[RequestState, Depends(require_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    clerk_user_id = auth.payload.get("sub")

    if not clerk_user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication",
        )

    db_user = await db.scalar(
        select(User).where(User.clerk_user_id == clerk_user_id)
    )

    if not db_user or not db_user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User not found or inactive",
        )

    return db_user


async def require_admin(
    db_user: Annotated[User, Depends(get_current_db_user)],
) -> User:
    if db_user.role.upper() != "ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )

    return db_user
