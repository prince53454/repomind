"""Password, token and cookie helpers for RepoMind authentication."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from repomind_core.config import Settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_secret_token() -> str:
    return secrets.token_urlsafe(32)


def create_access_token(settings: Settings, *, user_id: str, session_id: str) -> str:
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.auth_access_token_minutes)
    payload = {
        "sub": user_id,
        "sid": session_id,
        "type": "access",
        "iat": now,
        "exp": expires,
    }
    return jwt.encode(payload, settings.auth_secret_key, algorithm="HS256")


def decode_access_token(settings: Settings, token: str) -> dict[str, Any]:
    payload = jwt.decode(token, settings.auth_secret_key, algorithms=["HS256"])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def cookie_secure(settings: Settings) -> bool:
    return settings.environment in {"staging", "production"}


REFRESH_COOKIE_NAME = "repomind_refresh"
CSRF_COOKIE_NAME = "repomind_csrf"
REFRESH_COOKIE_PATH = "/api/v1/auth"
CSRF_COOKIE_PATH = "/"


def set_auth_cookies(
    response: Any, settings: Settings, refresh_token: str, csrf_token: str
) -> None:
    secure = cookie_secure(settings)
    max_age = settings.auth_refresh_token_days * 24 * 60 * 60
    same_site = "none" if secure else "lax"
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=same_site,
        path=REFRESH_COOKIE_PATH,
        max_age=max_age,
    )
    # Remove any cookie left on the old auth-only path before setting the root path.
    response.delete_cookie(
        key=CSRF_COOKIE_NAME, path=REFRESH_COOKIE_PATH, secure=secure, samesite="none" if secure else "lax"
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite="none" if secure else "lax",
        path=CSRF_COOKIE_PATH,
        max_age=max_age,
    )


def clear_auth_cookies(response: Any, settings: Settings) -> None:
    secure = cookie_secure(settings)
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME, path=REFRESH_COOKIE_PATH, secure=secure, samesite="none" if secure else "lax"
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME, path=REFRESH_COOKIE_PATH, secure=secure, samesite="strict"
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME, path=CSRF_COOKIE_PATH, secure=secure, samesite="none" if secure else "lax"
    )
