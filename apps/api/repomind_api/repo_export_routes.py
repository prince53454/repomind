"""Repository export and publish endpoints."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import urllib.request
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.ingestion import IngestionConfig, run_git
from repomind_api.models import ApprovalRequest, CodePatch, Repository, RepositoryFile, Workspace

router = APIRouter(tags=["repository-export"])


class PublishRequest(BaseModel):
    owner: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    base_branch: str = Field(default="main", min_length=1)
    branch_name: str | None = None
    commit_message: str = Field(default="Apply RepoMind changes")


def _github_request(
    method: str, path: str, token: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.loads(response.read().decode())
        return result if isinstance(result, dict) else {}


def _build_archive(repository_id: uuid.UUID) -> Path:
    """Archive the current working tree, including approved repairs, without Git metadata."""
    repo_root = IngestionConfig().storage_root / str(repository_id)
    with tempfile.NamedTemporaryFile(
        prefix=f"repomind-{repository_id}-", suffix=".zip", delete=False
    ) as handle:
        tmp_path = Path(handle.name)
    try:
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in repo_root.rglob("*"):
                relative = path.relative_to(repo_root)
                if not path.is_file() or path.is_symlink() or ".git" in relative.parts:
                    continue
                archive.write(path, relative.as_posix())
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return tmp_path


async def _resolve_repository(
    db: AsyncSession, repository_id: uuid.UUID, organization_id: uuid.UUID
) -> Repository:
    repository = await db.get(Repository, repository_id)
    if repository is None or repository.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    workspace = await db.get(Workspace, repository.workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repository


@router.get("/repositories/{repository_id}/download")
async def download_repository(
    repository_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    organization_id: uuid.UUID,
) -> FileResponse:
    # Download is also the explicit user action that applies previously approved repairs.
    await require_organization_membership(db, user, organization_id, "developer")
    repository = await _resolve_repository(db, repository_id, organization_id)
    repo_root = IngestionConfig().storage_root / str(repository.id)
    approved = list(
        await db.scalars(
            select(CodePatch)
            .where(
                CodePatch.repository_id == repository.id,
                CodePatch.status == "approved",
                CodePatch.deleted_at.is_(None),
            )
            .order_by(CodePatch.created_at.asc())
        )
    )
    if approved:
        if not (repo_root / ".git").is_dir():
            raise HTTPException(
                status_code=409,
                detail="Repository working copy is unavailable for safe repair application",
            )
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".patch", delete=False
        ) as handle:
            handle.write("\n".join(patch.diff for patch in approved))
            patch_path = Path(handle.name)
        try:
            await asyncio.to_thread(
                run_git,
                ["git", "-C", str(repo_root), "apply", "--check", str(patch_path)],
                timeout=120,
            )
            await asyncio.to_thread(
                run_git, ["git", "-C", str(repo_root), "apply", str(patch_path)], timeout=120
            )
            for patch in approved:
                patch.status = "applied"
            await db.commit()
        except Exception as exc:
            await db.rollback()
            raise HTTPException(
                status_code=409,
                detail=f"Approved repairs could not be applied: {str(exc)[:500]}",
            ) from exc
        finally:
            await asyncio.to_thread(patch_path.unlink, missing_ok=True)
    tmp_path = await asyncio.to_thread(_build_archive, repository.id)
    return FileResponse(
        tmp_path,
        media_type="application/zip",
        filename=f"{repository.name}-repaired.zip",
        background=BackgroundTask(tmp_path.unlink, missing_ok=True),
    )


@router.post("/repositories/{repository_id}/publish/github")
async def publish_to_github(
    repository_id: uuid.UUID,
    payload: PublishRequest,
    user: CurrentUser,
    db: DbSession,
    organization_id: uuid.UUID,
) -> dict[str, str]:
    await require_organization_membership(db, user, organization_id, "developer")
    repository = await _resolve_repository(db, repository_id, organization_id)
    approval = await db.scalar(
        select(ApprovalRequest)
        .where(
            ApprovalRequest.repository_id == repository_id,
            ApprovalRequest.action_type == "publish_to_github",
            ApprovalRequest.status == "approved",
        )
        .order_by(ApprovalRequest.decided_at.desc())
        .limit(1)
    )
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An approved publish approval is required",
        )
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GITHUB_TOKEN is not configured",
        )
    files = list(
        await db.scalars(
            select(RepositoryFile).where(RepositoryFile.repository_id == repository_id)
        )
    )
    owner = payload.owner
    repo = payload.repo
    base_branch = payload.base_branch
    branch = payload.branch_name or f"repomind-changes-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    base_ref = _github_request("GET", f"/repos/{owner}/{repo}/git/ref/heads/{base_branch}", token)
    base_sha = base_ref["object"]["sha"]
    base_commit = _github_request("GET", f"/repos/{owner}/{repo}/git/commits/{base_sha}", token)
    base_tree = base_commit["tree"]["sha"]
    storage_root = IngestionConfig().storage_root
    tree_entries = []
    for item in files:
        path = storage_root / str(repository.id) / item.path
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            content = ""
        blob = _github_request(
            "POST",
            f"/repos/{owner}/{repo}/git/blobs",
            token,
            {"content": content, "encoding": "utf-8"},
        )
        tree_entries.append(
            {"path": item.path, "mode": "100644", "type": "blob", "sha": blob["sha"]}
        )
    tree = _github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/trees",
        token,
        {"base_tree": base_tree, "tree": tree_entries},
    )
    commit = _github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/commits",
        token,
        {"message": payload.commit_message, "tree": tree["sha"], "parents": [base_sha]},
    )
    _github_request(
        "POST",
        f"/repos/{owner}/{repo}/git/refs",
        token,
        {"ref": f"refs/heads/{branch}", "sha": commit["sha"]},
    )
    pr_body = {
        "title": payload.commit_message,
        "head": branch,
        "base": base_branch,
        "body": "Published by RepoMind.",
    }
    pr = _github_request(
        "POST",
        f"/repos/{owner}/{repo}/pulls",
        token,
        pr_body,
    )
    return {"pull_request_url": str(pr.get("html_url", "")), "branch": branch}
