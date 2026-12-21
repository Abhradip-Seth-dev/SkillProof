from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from clerk_backend_api import (
    authenticate_request,
    AuthenticateRequestOptions,
)

from clerk_backend_api.security import (
    TokenVerificationError,
    VerifyTokenOptions,
    verify_token,
)
from clerk_backend_api.security.types import RequestState

from app.core.config import (
    CLERK_SECRET_KEY,
    CLERK_JWT_KEY,
    CLERK_AUTHORIZED_PARTIES,
)

http_bearer = HTTPBearer(auto_error=False)


def require_auth(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(http_bearer)
    ] = None,
) -> RequestState:

    state = authenticate_request(
        request,
        AuthenticateRequestOptions(
            secret_key=CLERK_SECRET_KEY,
            jwt_key=CLERK_JWT_KEY,
            authorized_parties=CLERK_AUTHORIZED_PARTIES,
            accepts_token=["session_token"],
        ),
    )

    if not state.is_signed_in:
        raise HTTPException(
            status_code=401,
            detail=(
                state.reason.name
                if state.reason
                else "Unauthorized"
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )

    return state


def verify_ws_token(token: str) -> str:
    """Verify a Clerk session JWT for WebSocket connections and return clerk_user_id."""
    if not token:
        raise HTTPException(status_code=401, detail="Missing token")
    try:
        payload = verify_token(
            token,
            VerifyTokenOptions(
                secret_key=CLERK_SECRET_KEY,
                jwt_key=CLERK_JWT_KEY,
                authorized_parties=CLERK_AUTHORIZED_PARTIES,
            ),
        )
    except TokenVerificationError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc

    sub = payload.get("sub") if isinstance(payload, dict) else None
    if not sub:
        raise HTTPException(status_code=401, detail="Token missing sub")
    return sub