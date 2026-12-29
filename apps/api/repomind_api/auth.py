"""Authentication endpoints and current-user dependency."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from repomind_api.audit import record_audit
from repomind_api.db import DbSession
from repomind_api.models import (
    EmailVerificationToken,
    Organization,
    OrganizationMembership,
    PasswordResetToken,
    User,
    UserSession,
    Workspace,
)
from repomind_api.rate_limit import rate_limit_dependency
from repomind_api.security import (
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    decode_access_token,
    generate_secret_token,
    hash_password,
    hash_token,
    set_auth_cookies,
    verify_password,
)
from repomind_core.config import Settings, get_settings

router = APIRouter(tags=["auth"])

MIN_PASSWORD_LENGTH = 8


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)
    full_name: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)


class RequestPasswordResetRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None
    is_verified: bool
    is_active: bool
    created_at: datetime


class OrganizationSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str


class RegisterResponse(BaseModel):
    user: UserResponse


class LoginResponse(BaseModel):
    access_token: str
    csrf_token: str
    token_type: str = "bearer"
    user: UserResponse


class MeResponse(BaseModel):
    user: UserResponse
    organizations: list[OrganizationSummary]


def _user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def get_current_user(
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization[7:].strip()
    try:
        payload = decode_access_token(settings, token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token"
        ) from exc

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token"
        ) from exc

    session = await db.get(UserSession, session_id)
    if session is None or session.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session not found")
    if session.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
    if _as_utc(session.expires_at) <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/auth/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RegisterResponse:
    rate_limit = rate_limit_dependency(5, 3600, "register")
    await rate_limit(request, settings)

    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        )

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        is_verified=True,
    )
    db.add(user)
    await db.flush()

    # A simple account: no email verification or token workflow.
    organization_name = f"{(user.full_name or user.email.split('@')[0])}'s workspace"
    organization_slug = f"workspace-{user.id.hex[:12]}"
    organization = Organization(
        name=organization_name,
        slug=organization_slug,
        owner_id=user.id,
    )
    db.add(organization)
    await db.flush()
    db.add(
        OrganizationMembership(
            organization_id=organization.id,
            user_id=user.id,
            role="owner",
        )
    )
    db.add(Workspace(organization_id=organization.id, name="Default", slug="default"))
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=organization.id,
        action="auth.register",
        target_type="user",
        target_id=str(user.id),
        metadata={"email": user.email},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return RegisterResponse(user=_user_response(user))


@router.post("/auth/verify-email", status_code=status.HTTP_200_OK)
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, bool]:
    rate_limit = rate_limit_dependency(10, 3600, "verify-email")
    await rate_limit(request, settings)

    token_hash = hash_token(payload.token)
    token = await db.scalar(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
    )
    if token is None or token.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token"
        )
    if _as_utc(token.expires_at) <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token expired"
        )

    user = await db.get(User, token.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token"
        )
    user.is_verified = True
    token.used_at = datetime.now(UTC)
    await db.commit()
    return {"verified": True}


@router.post("/auth/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    await rate_limit_dependency(10, 900, "login-ip")(request, settings)
    await rate_limit_dependency(5, 900, "login-email")(request, settings)

    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    refresh_token = generate_secret_token()
    csrf_token = generate_secret_token()
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        user_agent=request.headers.get("user-agent"),
        ip_address=_client_ip(request),
        expires_at=datetime.now(UTC) + timedelta(days=settings.auth_refresh_token_days),
    )
    db.add(session)
    await db.flush()
    access_token = create_access_token(settings, user_id=str(user.id), session_id=str(session.id))
    await db.commit()

    set_auth_cookies(response, settings, refresh_token, csrf_token)
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=None,
        action="auth.login",
        target_type="user",
        target_id=str(user.id),
        metadata={"email": user.email},
        ip_address=_client_ip(request),
    )
    await db.commit()

    return LoginResponse(
        access_token=access_token,
        csrf_token=csrf_token,
        user=_user_response(user),
    )


@router.post("/auth/refresh", response_model=LoginResponse)
async def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    await rate_limit_dependency(20, 900, "refresh")(request, settings)

    refresh_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("x-csrf-token")
    if (
        refresh_cookie is None
        or csrf_cookie is None
        or csrf_header is None
        or csrf_cookie != csrf_header
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")

    session = await db.scalar(
        select(UserSession).where(UserSession.refresh_token_hash == hash_token(refresh_cookie))
    )
    if session is None or session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    if _as_utc(session.expires_at) <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired"
        )

    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")

    session.revoked_at = datetime.now(UTC)
    new_refresh_token = generate_secret_token()
    new_csrf_token = generate_secret_token()
    new_session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(new_refresh_token),
        user_agent=request.headers.get("user-agent"),
        ip_address=_client_ip(request),
        expires_at=datetime.now(UTC) + timedelta(days=settings.auth_refresh_token_days),
    )
    db.add(new_session)
    await db.flush()
    access_token = create_access_token(
        settings, user_id=str(user.id), session_id=str(new_session.id)
    )
    await db.commit()

    set_auth_cookies(response, settings, new_refresh_token, new_csrf_token)
    return LoginResponse(
        access_token=access_token,
        csrf_token=new_csrf_token,
        user=_user_response(user),
    )


@router.post("/auth/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    response: Response,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, bool]:
    refresh_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("x-csrf-token")
    if refresh_cookie is not None and (
        csrf_cookie is None or csrf_header is None or csrf_cookie != csrf_header
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")

    if refresh_cookie is not None:
        session = await db.scalar(
            select(UserSession).where(UserSession.refresh_token_hash == hash_token(refresh_cookie))
        )
        if session is not None and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            await db.commit()

    clear_auth_cookies(response, settings)
    return {"logged_out": True}


@router.get("/auth/me", response_model=MeResponse)
async def me(
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> MeResponse:
    memberships = list(
        await db.scalars(
            select(OrganizationMembership).where(OrganizationMembership.user_id == user.id)
        )
    )
    orgs: list[OrganizationSummary] = []
    for membership in memberships:
        org = await db.get(Organization, membership.organization_id)
        if org is not None:
            orgs.append(
                OrganizationSummary(id=org.id, name=org.name, slug=org.slug, role=membership.role)
            )
    return MeResponse(user=_user_response(user), organizations=orgs)


@router.post("/auth/request-password-reset", status_code=status.HTTP_200_OK)
async def request_password_reset(
    payload: RequestPasswordResetRequest,
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, str | None]:
    await rate_limit_dependency(5, 3600, "password-reset-request")(request, settings)

    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    dev_token: str | None = None
    if user is not None and user.is_active:
        raw_token = generate_secret_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(UTC)
                + timedelta(hours=settings.auth_password_reset_token_hours),
            )
        )
        await db.commit()
        await record_audit(
            db,
            actor_user_id=user.id,
            organization_id=None,
            action="auth.password_reset_requested",
            target_type="user",
            target_id=str(user.id),
            ip_address=_client_ip(request),
        )
        await db.commit()
        if settings.environment != "production":
            dev_token = raw_token

    return {
        "message": "If the account exists, a password reset token has been created.",
        "reset_token": dev_token,
    }


@router.post("/auth/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, bool]:
    await rate_limit_dependency(10, 3600, "password-reset")(request, settings)

    token = await db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(payload.token))
    )
    if token is None or token.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token")
    if _as_utc(token.expires_at) <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired")

    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token")

    user.password_hash = hash_password(payload.new_password)
    token.used_at = datetime.now(UTC)
    sessions = list(await db.scalars(select(UserSession).where(UserSession.user_id == user.id)))
    for session in sessions:
        if session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=None,
        action="auth.password_reset",
        target_type="user",
        target_id=str(user.id),
        ip_address=_client_ip(request),
    )
    await db.commit()
    return {"password_reset": True}


@router.post("/auth/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, bool]:
    await rate_limit_dependency(5, 3600, "change-password")(request, settings)

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect"
        )

    user.password_hash = hash_password(payload.new_password)
    sessions = list(await db.scalars(select(UserSession).where(UserSession.user_id == user.id)))
    for session in sessions:
        if session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
    await db.commit()

    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=None,
        action="auth.password_changed",
        target_type="user",
        target_id=str(user.id),
        ip_address=_client_ip(request),
    )
    await db.commit()
    return {"password_changed": True}


@router.patch("/auth/me", response_model=UserResponse)
async def update_profile(
    payload: UpdateProfileRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> UserResponse:
    if payload.full_name is not None:
        user.full_name = payload.full_name
    await db.commit()
    await record_audit(
        db,
        actor_user_id=user.id,
        organization_id=None,
        action="auth.profile_updated",
        target_type="user",
        target_id=str(user.id),
        metadata={"full_name": user.full_name},
        ip_address=_client_ip(request),
    )
    await db.commit()
    return _user_response(user)
