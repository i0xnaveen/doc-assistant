import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response, status
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.auth import CurrentUserId
from app.config import settings
from app.db import get_pool
from app.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    needs_rehash,
    new_refresh_token,
    verify_password,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_PATH = "/auth"  # the browser sends the cookie only to these endpoints
# A refresh token that was rotated this recently may still be presented (two tabs refreshing at
# the same moment). Presenting it any later looks like theft and ends every session of the user.
REUSE_GRACE = timedelta(seconds=10)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=80)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        return v or None


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None = None


class SessionOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: UserOut


def _session(user: dict) -> SessionOut:
    return SessionOut(
        access_token=create_access_token(str(user["id"]), user["email"]),
        expires_in=settings.access_token_minutes * 60,
        user=UserOut(id=user["id"], email=user["email"], name=user["name"]),
    )


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.refresh_cookie_name,
        token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,  # JavaScript can't read it, so an XSS bug can't steal it
        secure=settings.cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=REFRESH_COOKIE_PATH)


def _issue_refresh_token(conn, user_id) -> str:
    token, token_hash = new_refresh_token()
    conn.execute(
        "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user_id, token_hash, datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)),
    )
    return token


@router.post("/register", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, response: Response):
    if not settings.allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is closed")
    password_hash = hash_password(body.password)
    try:
        with get_pool().connection() as conn:
            user = conn.execute(
                "INSERT INTO users (email, name, password_hash) VALUES (%s, %s, %s) RETURNING id, email, name",
                (body.email.strip(), body.name, password_hash),
            ).fetchone()
            refresh = _issue_refresh_token(conn, user["id"])
    except UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists") from None
    _set_refresh_cookie(response, refresh)
    return _session(user)


@router.post("/login", response_model=SessionOut)
def login(body: Credentials, response: Response):
    with get_pool().connection() as conn:
        user = conn.execute(
            "SELECT id, email, name, password_hash FROM users WHERE lower(email) = lower(%s)",
            (body.email,),
        ).fetchone()
        ok = verify_password(body.password, user["password_hash"] if user else None)
        if not ok:
            # The same answer whether the email exists or not, so it can't be used to find accounts.
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
        if needs_rehash(user["password_hash"]):  # hashing settings were strengthened since sign-up
            conn.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(body.password), user["id"]))
        conn.execute("DELETE FROM refresh_tokens WHERE expires_at < now() - interval '1 day'")  # tidy up
        refresh = _issue_refresh_token(conn, user["id"])
    _set_refresh_cookie(response, refresh)
    return _session(user)


@router.post("/refresh", response_model=SessionOut)
def refresh(response: Response, refresh_token: Annotated[str | None, Cookie(alias=settings.refresh_cookie_name)] = None):
    """Trade a valid refresh cookie for a new access token, and rotate the refresh token."""

    def reject(detail: str = "Session expired"):
        _clear_refresh_cookie(response)
        return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})

    if not refresh_token:
        raise reject("Not signed in")
    token_hash = hash_refresh_token(refresh_token)
    now = datetime.now(timezone.utc)

    with get_pool().connection() as conn:
        # Atomically take the token: only one caller can revoke a still-valid token.
        row = conn.execute(
            """UPDATE refresh_tokens SET revoked_at = now(), rotated_at = now()
               WHERE token_hash = %s AND revoked_at IS NULL AND expires_at > now()
               RETURNING user_id""",
            (token_hash,),
        ).fetchone()
        if row:
            user = conn.execute("SELECT id, email, name FROM users WHERE id = %s", (row["user_id"],)).fetchone()
            new_token = _issue_refresh_token(conn, user["id"])
            _set_refresh_cookie(response, new_token)
            return _session(user)

        # Not usable. Why? Unknown, expired, or already used.
        old = conn.execute(
            "SELECT user_id, rotated_at, expires_at FROM refresh_tokens WHERE token_hash = %s", (token_hash,)
        ).fetchone()
        if old is None or old["expires_at"] <= now:
            raise reject()
        if old["rotated_at"] is not None and now - old["rotated_at"] <= REUSE_GRACE:
            # Another tab just rotated it and already has the new cookie. Hand out an access token only.
            user = conn.execute("SELECT id, email, name FROM users WHERE id = %s", (old["user_id"],)).fetchone()
            return _session(user)
        # A used token came back later: someone may have copied it. End all of this user's sessions.
        conn.execute(
            "UPDATE refresh_tokens SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL", (old["user_id"],)
        )
        log.warning("refresh token reuse detected for user %s; all sessions revoked", old["user_id"])
    raise reject()


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, refresh_token: Annotated[str | None, Cookie(alias=settings.refresh_cookie_name)] = None):
    if refresh_token:
        with get_pool().connection() as conn:
            # Deleted, not just revoked: a revoked-moments-ago token is accepted by the refresh
            # grace window (meant for rotation), and a signed-out token must never work again.
            conn.execute("DELETE FROM refresh_tokens WHERE token_hash = %s", (hash_refresh_token(refresh_token),))
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user_id: CurrentUserId):
    with get_pool().connection() as conn:
        user = conn.execute("SELECT id, email, name FROM users WHERE id = %s", (user_id,)).fetchone()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists")
    return user
