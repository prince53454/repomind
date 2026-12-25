"""Integration tests for RepoMind authentication flows."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine

from repomind_api.main import create_app
from repomind_core.config import Settings, get_settings
from repomind_core.db import Base


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        log_level="WARNING",
        log_json=True,
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        auth_secret_key="test-secret-key-with-at-least-32-bytes!!",
        auth_access_token_minutes=15,
        auth_refresh_token_days=30,
    )


@pytest.fixture
def auth_client() -> Iterator[TestClient]:
    os.environ["REPOMIND_AUTH_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes!!"
    get_settings.cache_clear()
    app = create_app(_test_settings())
    with TestClient(app) as client:
        engine: AsyncEngine = app.state.engine

        async def create_tables() -> None:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

        async def drop_tables() -> None:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.drop_all)

        asyncio.run(create_tables())
        try:
            yield client
        finally:
            asyncio.run(drop_tables())


def test_register_requires_email_verification_before_login(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "strong-password-123",
            "full_name": "Alice",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["is_verified"] is False
    assert body["verification_token"]

    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "strong-password-123"},
    )
    assert login_response.status_code == 401

    verify_response = auth_client.post(
        "/api/v1/auth/verify-email",
        json={"token": body["verification_token"]},
    )
    assert verify_response.status_code == 200
    assert verify_response.json() == {"verified": True}


def test_login_refresh_and_logout_rotate_tokens(auth_client: TestClient) -> None:
    register = auth_client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "password": "strong-password-123"},
    )
    assert register.status_code == 201
    auth_client.post(
        "/api/v1/auth/verify-email",
        json={"token": register.json()["verification_token"]},
    )

    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "strong-password-123"},
    )
    assert login.status_code == 200
    access_token = login.json()["access_token"]
    assert auth_client.cookies.get("repomind_refresh")
    assert auth_client.cookies.get("repomind_csrf")

    me = auth_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "bob@example.com"

    csrf_token = auth_client.cookies.get("repomind_csrf")
    refresh = auth_client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_token})
    assert refresh.status_code == 200
    assert refresh.json()["access_token"] != access_token

    csrf_token = auth_client.cookies.get("repomind_csrf")
    logout = auth_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout.status_code == 200
    assert logout.json() == {"logged_out": True}


def test_password_reset_revokes_sessions(auth_client: TestClient) -> None:
    register = auth_client.post(
        "/api/v1/auth/register",
        json={"email": "carol@example.com", "password": "strong-password-123"},
    )
    auth_client.post(
        "/api/v1/auth/verify-email",
        json={"token": register.json()["verification_token"]},
    )
    login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "strong-password-123"},
    )
    assert login.status_code == 200

    reset_request = auth_client.post(
        "/api/v1/auth/request-password-reset",
        json={"email": "carol@example.com"},
    )
    assert reset_request.status_code == 200
    reset_token = reset_request.json()["reset_token"]
    assert reset_token

    reset = auth_client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "new-strong-password-456"},
    )
    assert reset.status_code == 200
    assert reset.json() == {"password_reset": True}

    old_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "strong-password-123"},
    )
    assert old_login.status_code == 401

    new_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "new-strong-password-456"},
    )
    assert new_login.status_code == 200


def test_unauthorized_and_privilege_escalation_are_blocked(auth_client: TestClient) -> None:
    owner_register = auth_client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "strong-password-123"},
    )
    auth_client.post(
        "/api/v1/auth/verify-email",
        json={"token": owner_register.json()["verification_token"]},
    )
    owner_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "strong-password-123"},
    )
    owner_token = owner_login.json()["access_token"]

    viewer_register = auth_client.post(
        "/api/v1/auth/register",
        json={"email": "viewer@example.com", "password": "strong-password-123"},
    )
    auth_client.post(
        "/api/v1/auth/verify-email",
        json={"token": viewer_register.json()["verification_token"]},
    )
    viewer_login = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@example.com", "password": "strong-password-123"},
    )
    viewer_token = viewer_login.json()["access_token"]

    org = auth_client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "slug": "acme"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    add_viewer = auth_client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert add_viewer.status_code == 201

    forbidden_workspace = auth_client.post(
        f"/api/v1/organizations/{org_id}/workspaces",
        json={"name": "Core", "slug": "core"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert forbidden_workspace.status_code == 403

    workspace = auth_client.post(
        f"/api/v1/organizations/{org_id}/workspaces",
        json={"name": "Core", "slug": "core"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert workspace.status_code == 201
    workspace_id = workspace.json()["id"]

    repository = auth_client.post(
        f"/api/v1/organizations/{org_id}/workspaces/{workspace_id}/repositories",
        json={"name": "payments", "default_branch": "main"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert repository.status_code == 201
    repository_id = repository.json()["id"]

    unauthenticated = auth_client.get(f"/api/v1/repositories/{repository_id}")
    assert unauthenticated.status_code == 401

    escalation = auth_client.put(
        f"/api/v1/repositories/{repository_id}/permissions",
        json={"user_id": viewer_register.json()["user"]["id"], "permission": "admin"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert escalation.status_code == 403
