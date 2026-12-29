"""Integration tests for the repository ingestion engine."""

from __future__ import annotations

import io
import os
import subprocess
import tempfile
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repomind_api.main import create_app
from repomind_core.config import Settings, get_settings
from repomind_core.db import Base

os.environ.setdefault("REPOMIND_ENVIRONMENT", "test")


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        log_level="WARNING",
        log_json=True,
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        auth_secret_key="test-secret-key-with-at-least-32-bytes!!",
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    os.environ["REPOMIND_AUTH_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes!!"
    get_settings.cache_clear()
    app = create_app(_settings())
    with TestClient(app) as c:
        import asyncio

        engine = app.state.engine

        async def create_tables() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

        async def drop_tables() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)

        asyncio.run(create_tables())
        try:
            yield c
        finally:
            asyncio.run(drop_tables())


def _register_and_login(client: TestClient, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register", json={"email": email, "password": "strong-password-123"}
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "strong-password-123"}
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def _create_org_workspace_repo(client: TestClient, token: str) -> tuple[str, str]:
    org = client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "slug": "acme"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert org.status_code == 201
    org_id = org.json()["id"]
    ws = client.post(
        f"/api/v1/organizations/{org_id}/workspaces",
        json={"name": "Core", "slug": "core"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ws.status_code == 201
    ws_id = ws.json()["id"]
    repo = client.post(
        f"/api/v1/organizations/{org_id}/workspaces/{ws_id}/repositories",
        json={"name": "demo", "default_branch": "main"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert repo.status_code == 201
    return org_id, repo.json()["id"]


def _init_temp_repo() -> str:
    d = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-b", "main", d], check=True, capture_output=True)
    subprocess.run(["git", "-C", d, "config", "user.email", "t@t.com"], check=True)
    subprocess.run(["git", "-C", d, "config", "user.name", "T"], check=True)
    (Path(d) / "README.md").write_text("# hello\n")
    (Path(d) / "main.py").write_text("print('hi')\n")
    subprocess.run(["git", "-C", d, "add", "."], check=True)
    subprocess.run(["git", "-C", d, "commit", "-m", "initial"], check=True, capture_output=True)
    return d


def test_ingestion_success(client: TestClient) -> None:
    token = _register_and_login(client, "ing@example.com")
    _org_id, repo_id = _create_org_workspace_repo(client, token)
    repo_path = _init_temp_repo()
    try:
        resp = client.post(
            f"/api/v1/repositories/{repo_id}/ingestions",
            json={"clone_url": repo_path, "branch": "main"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["status"] == "succeeded"
        assert body["file_count"] == 2
        assert "python" in body["supported_languages"]
        assert body["commit_sha"]
    finally:
        import shutil

        shutil.rmtree(repo_path, ignore_errors=True)


def test_ingestion_status_and_not_found(client: TestClient) -> None:
    token = _register_and_login(client, "ing2@example.com")
    _org_id, repo_id = _create_org_workspace_repo(client, token)
    repo_path = _init_temp_repo()
    try:
        resp = client.post(
            f"/api/v1/repositories/{repo_id}/ingestions",
            json={"clone_url": repo_path, "branch": "main"},
            headers={"Authorization": f"Bearer {token}"},
        )
        job_id = resp.json()["id"]
        status_resp = client.get(
            f"/api/v1/ingestions/{job_id}", headers={"Authorization": f"Bearer {token}"}
        )
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "succeeded"
    finally:
        import shutil

        shutil.rmtree(repo_path, ignore_errors=True)

    # not found
    import uuid

    nf = client.get(
        f"/api/v1/ingestions/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"}
    )
    assert nf.status_code == 404


def test_webhook_signature_verification() -> None:
    from repomind_api.ingestion import verify_webhook_signature

    secret = "topsecret"
    payload = b'{"ref":"refs/heads/main"}'
    sig = (
        "sha256="
        + __import__("hmac").new(secret.encode(), payload, __import__("hashlib").sha256).hexdigest()
    )
    assert verify_webhook_signature(payload, sig, secret) is True
    assert verify_webhook_signature(payload, "sha256=deadbeef", secret) is False
    assert verify_webhook_signature(payload, None, secret) is False


def test_safe_path_traversal() -> None:
    import tempfile
    from pathlib import Path

    from repomind_api.ingestion import is_safe_relative_path, resolve_within

    assert is_safe_relative_path("a/b.py") is True
    assert is_safe_relative_path("../etc/passwd") is False
    assert is_safe_relative_path("/etc/passwd") is False
    root = Path(tempfile.mkdtemp())
    assert resolve_within(root, "sub/file.txt") is not None
    assert resolve_within(root, "../escape") is None


def test_symlink_rejection() -> None:
    import os
    import tempfile

    from repomind_api.ingestion import reject_symlinks

    d = tempfile.mkdtemp()
    # create a symlink inside
    target = os.path.join(d, "real.txt")
    with open(target, "w") as f:
        f.write("x")
    link = os.path.join(d, "link.txt")
    try:
        os.symlink(target, link)
    except OSError:
        pytest.skip("symlink not supported")
    found = reject_symlinks(Path(d))
    assert len(found) >= 1

def test_zip_repository_import_success(client: TestClient) -> None:
    token = _register_and_login(client, "zip-ing@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    org = client.post(
        "/api/v1/organizations",
        json={"name": "ZIP Org", "slug": "zip-org"},
        headers=headers,
    )
    assert org.status_code == 201
    org_id = org.json()["id"]
    workspace = client.post(
        f"/api/v1/organizations/{org_id}/workspaces",
        json={"name": "ZIP Workspace", "slug": "zip-workspace"},
        headers=headers,
    )
    assert workspace.status_code == 201
    workspace_id = workspace.json()["id"]

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample-repo/README.md", "# uploaded repo\n")
        archive.writestr("sample-repo/main.py", "print('zip import')\n")

    response = client.post(
        f"/api/v1/organizations/{org_id}/workspaces/{workspace_id}/repositories/upload"
        "?name=zip-demo&branch=main",
        content=archive_buffer.getvalue(),
        headers={**headers, "Content-Type": "application/zip"},
    )
    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "succeeded"
    assert result["file_count"] == 2
    assert result["error_message"] is None

