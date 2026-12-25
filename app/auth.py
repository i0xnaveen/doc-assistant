"""The identity of the caller. Every protected endpoint depends on CurrentUserId, so the rest of
the code (documents, search, chat) only ever sees a verified user id taken from the JWT."""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.security import TokenError, decode_access_token

_bearer = HTTPBearer(auto_error=False)  # we raise our own 401 so the body and headers are consistent


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_user_id(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if creds is None:
        raise _unauthorized("Not authenticated")
    try:
        claims = decode_access_token(creds.credentials)
    except TokenError as e:
        raise _unauthorized("Token expired" if e.reason == "expired" else "Invalid token") from None
    return claims["sub"]


CurrentUserId = Annotated[str, Depends(current_user_id)]
