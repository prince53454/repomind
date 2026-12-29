"""ZIP repository import endpoint.

Archives are validated and converted into a temporary local Git repository before
being passed through the same ingestion/indexing pipeline as URL imports.
"""
from __future__ import annotations

import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from repomind_api.auth import CurrentUser
from repomind_api.authorization import require_organization_membership
from repomind_api.db import DbSession
from repomind_api.ingestion import IngestionEngine, IngestionError, run_git
from repomind_api.models import Repository, Workspace

router = APIRouter(tags=["repository-import"])
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_EXTRACTED_BYTES = 500 * 1024 * 1024
MAX_ARCHIVE_FILES = 10000


@router.post(
    "/organizations/{organization_id}/workspaces/{workspace_id}/repositories/upload",
    status_code=status.HTTP_201_CREATED,
)
async def upload_repository_zip(
    organization_id: uuid.UUID,
    workspace_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    name: str = Form(min_length=1, max_length=200),
    branch: str = Form(default="main", min_length=1, max_length=100),
    archive: UploadFile = File(...),
) -> dict[str, object]:
    await require_organization_membership(db, user, organization_id, "developer")
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None or workspace.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Workspace not found")

    existing = await db.scalar(
        select(Repository).where(
            Repository.workspace_id == workspace_id,
            Repository.name == name,
            Repository.deleted_at.is_(None),
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Repository name already exists")

    payload = await archive.read(MAX_ARCHIVE_BYTES + 1)
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise HTTPException(status_code=413, detail="ZIP file exceeds the 100 MB upload limit")
    if not zipfile.is_zipfile(__import__("io").BytesIO(payload)):
        raise HTTPException(status_code=400, detail="Upload a valid .zip repository archive")

    repository = Repository(
        workspace_id=workspace_id, name=name.strip(), default_branch=branch.strip() or "main"
    )
    db.add(repository)
    await db.flush()

    with tempfile.TemporaryDirectory(prefix="repomind-upload-") as temp:
        root = Path(temp) / "source"
        root.mkdir()
        total = 0
        count = 0
        try:
            with zipfile.ZipFile(__import__("io").BytesIO(payload)) as zipped:
                for item in zipped.infolist():
                    if item.is_dir():
                        continue
                    count += 1
                    if count > MAX_ARCHIVE_FILES:
                        raise HTTPException(status_code=413, detail="ZIP contains too many files")
                    raw_name = item.filename.replace("\\", "/")
                    relative = PurePosixPath(raw_name)
                    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
                        raise HTTPException(status_code=400, detail="ZIP contains an unsafe file path")
                    # Reject Unix symlinks and other special file types.
                    mode = (item.external_attr >> 16) & 0xFFFF
                    if mode and (mode & 0o170000) not in {0, 0o100000, 0o040000}:
                        raise HTTPException(status_code=400, detail="ZIP contains a link or special file")
                    total += item.file_size
                    if total > MAX_EXTRACTED_BYTES:
                        raise HTTPException(status_code=413, detail="Uncompressed ZIP exceeds 500 MB")
                    destination = root.joinpath(*relative.parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with zipped.open(item) as source, destination.open("wb") as target:
                        shutil.copyfileobj(source, target, length=1024 * 1024)
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=400, detail="Invalid ZIP archive") from exc

        # GitHub ZIP downloads commonly wrap files in a single root directory.
        children = list(root.iterdir())
        if len(children) == 1 and children[0].is_dir() and not (children[0] / ".git").exists():
            source_root = children[0]
        else:
            source_root = root
        run_git(["git", "init", "-b", branch], cwd=source_root, timeout=30)
        run_git(["git", "add", "-A"], cwd=source_root, timeout=120)
        run_git(
            ["git", "-c", "user.name=RepoMind Import", "-c",
             "user.email=import@repomind.local", "commit", "--allow-empty",
             "-m", "Import uploaded repository"],
            cwd=source_root,
            timeout=120,
        )

        engine = IngestionEngine(db)
        job = await engine.create_job(repository.id, organization_id, branch, clone_url=str(source_root))
        await db.commit()
        try:
            await engine.run_job(job.id, clone_url=str(source_root))
            await db.commit()
            await db.refresh(job)
        except Exception as exc:
            await db.commit()
            await db.refresh(job)
            return {
                "repository_id": str(repository.id),
                "job_id": str(job.id),
                "status": job.status,
                "file_count": job.file_count,
                "error_message": job.error_message or str(exc)[:1000],
            }
        return {
            "repository_id": str(repository.id),
            "job_id": str(job.id),
            "status": job.status,
            "file_count": job.file_count,
            "error_message": job.error_message,
        }
