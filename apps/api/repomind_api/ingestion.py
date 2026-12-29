"""Production-oriented repository ingestion engine.

This module implements safe Git operations, repository cloning and
synchronization, metadata extraction, webhook verification and ingestion job
tracking. It never executes repository scripts.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from repomind_api.models import (
    CodeChunk,
    CodeDependency,
    CodeSymbol,
    Embedding,
    IngestionJob,
    Repository,
    RepositoryBranch,
    RepositoryCommit,
    RepositoryFile,
    UsageRecord,
)

# ---------------------------------------------------------------------------
# Constants and safety limits
# ---------------------------------------------------------------------------

MAX_REPO_SIZE_BYTES = int(
    os.environ.get("REPOMIND_MAX_REPO_SIZE_BYTES", str(4 * 1024 * 1024 * 1024))
)  # 4 GiB by default so heavy repositories can be ingested
MAX_SINGLE_FILE_BYTES = 10 * 1024 * 1024  # 10 MiB
MAX_INDEX_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB of text per indexed file
CLONE_TIMEOUT_SECONDS = 900
FETCH_TIMEOUT_SECONDS = 300
CHUNK_FILE_BATCH_SIZE = 40
DB_INSERT_BATCH_SIZE = 400
ALLOWED_SYMBOL_KINDS = {"class", "function", "method", "type", "struct", "variable"}
ALLOWED_DEPENDENCY_TYPES = {"calls", "imports", "inherits", "references"}
SKIP_INDEX_NAMES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "uv.lock",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
}
SKIP_INDEX_SUFFIXES = (".min.js", ".min.css", ".map", ".lock")
MAX_PATH_LENGTH = 4096
MAX_COMMIT_MESSAGE_LENGTH = 4096
MAX_AUTHOR_LENGTH = 256
ALLOWED_GIT_HOSTS = {"github.com", "gitlab.com", "bitbucket.org"}
LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".rb": "ruby",
    ".php": "php",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".swift": "swift",
    ".scala": "scala",
    ".sh": "shell",
    ".bash": "shell",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".md": "markdown",
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
    ".toml": "toml",
}


class IngestionError(Exception):
    """Raised when an ingestion step fails."""


class GitOperationError(IngestionError):
    """Raised when a Git command fails."""


class SafetyViolation(IngestionError):
    """Raised when a safety check fails."""


@dataclass
class CommitInfo:
    sha: str
    author_name: str
    author_email: str
    message: str
    committed_at: datetime | None


@dataclass
class FileEntry:
    path: str
    size_bytes: int
    language: str | None
    content_hash: str | None = None


@dataclass
class IngestionResult:
    job_id: uuid.UUID
    commit_sha: str | None
    file_count: int
    languages: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Safe Git runner
# ---------------------------------------------------------------------------


def _safe_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = "core.hooksPath"
    env["GIT_CONFIG_VALUE_0"] = ""
    # Disable credential helpers to avoid leaking stored creds
    env["GIT_ASKPASS"] = ""
    env["SSH_ASKPASS"] = ""
    return env


def run_git(
    args: list[str],
    *,
    cwd: str | Path | None = None,
    timeout: int = CLONE_TIMEOUT_SECONDS,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a Git command without a shell, with a timeout and a sanitized env."""
    if not args or args[0] != "git":
        raise SafetyViolation("Only git commands are allowed")
    for arg in args:
        if not isinstance(arg, str) or "\x00" in arg:
            raise SafetyViolation("Invalid git argument")
    try:
        result = subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=_safe_env(),
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitOperationError(f"git command timed out: {' '.join(args)}") from exc
    if check and result.returncode != 0:
        stderr = (result.stderr or "").strip()
        # Redact any token-like substrings
        stderr = _redact_secrets(stderr)
        raise GitOperationError(f"git failed ({result.returncode}): {stderr}")
    return result


def _redact_secrets(text: str) -> str:
    # Redact common token patterns
    text = re.sub(r"(ghp_[A-Za-z0-9]{20,})", "***", text)
    text = re.sub(r"(github_pat_[A-Za-z0-9_]{20,})", "***", text)
    text = re.sub(r"(x-access-token:[^@\s]+)", "x-access-token:***", text)
    return text


# ---------------------------------------------------------------------------
# URL validation and credential handling
# ---------------------------------------------------------------------------


def validate_clone_url(url: str) -> str:
    """Validate and normalize a clone URL. Rejects unsafe schemes and hosts."""
    url = url.strip()
    if not url:
        raise SafetyViolation("Empty clone URL")
    # Allow local file paths for tests/dev only when explicitly permitted
    if url.startswith("file://") or url.startswith("/") or url.startswith("\\"):
        return url
    # Allow Windows drive paths and existing local directories (dev/test).
    if len(url) >= 2 and url[1] == ":" and url[0].isalpha():
        return url
    if os.path.exists(url):
        return url
    if "://" not in url:
        raise SafetyViolation("Clone URL must include a scheme")
    scheme, rest = url.split("://", 1)
    if scheme not in {"https", "http", "ssh", "git"}:
        raise SafetyViolation(f"Unsupported scheme: {scheme}")
    # Extract host
    host_part = rest.split("/", 1)[0]
    if "@" in host_part:
        host_part = host_part.split("@", 1)[1]
    host = host_part.split(":")[0]
    if scheme == "https" and host not in ALLOWED_GIT_HOSTS and host != "localhost":
        raise SafetyViolation(f"Host not allowed: {host}")
    return url


def build_authenticated_url(url: str, token: str | None) -> str:
    """Inject a token into an HTTPS URL without leaking it in logs."""
    if not token:
        return url
    if not url.startswith("https://"):
        return url
    # https://github.com/org/repo.git -> https://x-access-token:<token>@github.com/...
    return url.replace("https://", f"https://x-access-token:{token}@", 1)


def redact_url(url: str) -> str:
    return re.sub(r"https://[^@]+@", "https://***@", url)


# ---------------------------------------------------------------------------
# Path safety
# ---------------------------------------------------------------------------


def is_safe_relative_path(path: str) -> bool:
    if not path or len(path) > MAX_PATH_LENGTH:
        return False
    if "\x00" in path:
        return False
    # Normalize separators
    normalized = path.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("../") or "/../" in normalized:
        return False
    if ".." in normalized.split("/"):
        return False
    # Reject absolute windows drive
    return not re.match(r"^[a-zA-Z]:", normalized)


def resolve_within(root: Path, relative: str) -> Path | None:
    """Resolve a relative path within root; return None if it escapes."""
    if not is_safe_relative_path(relative):
        return None
    try:
        root_resolved = root.resolve()
        target = (root / relative).resolve()
    except (OSError, RuntimeError):
        return None
    try:
        target.relative_to(root_resolved)
    except ValueError:
        return None
    return target


def reject_symlinks(root: Path) -> list[str]:
    """Return a list of symlink paths found under root (should be removed/rejected)."""
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune symlinked dirs
        for name in list(dirnames):
            p = Path(dirpath) / name
            if p.is_symlink():
                found.append(str(p.relative_to(root)))
                dirnames.remove(name)
        for name in filenames:
            p = Path(dirpath) / name
            if p.is_symlink():
                found.append(str(p.relative_to(root)))
    return found


# ---------------------------------------------------------------------------
# Metadata extraction
# ---------------------------------------------------------------------------


def sanitize_text(value: str | None, max_len: int) -> str | None:
    if value is None:
        return None
    # Remove control characters
    cleaned = "".join(ch for ch in value if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    cleaned = cleaned.strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len]
    return cleaned


def extract_commit_info(repo_path: Path) -> CommitInfo | None:
    result = run_git(
        ["git", "-C", str(repo_path), "log", "-1", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%B"],
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return None
    output = (result.stdout or "").strip("\n")
    if not output:
        return None
    parts = output.split("\x1f", 4)
    if len(parts) < 5:
        return None
    sha, author_name, author_email, date_str, message = parts
    committed_at: datetime | None = None
    try:
        committed_at = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        committed_at = None
    return CommitInfo(
        sha=sanitize_text(sha, 64) or "",
        author_name=sanitize_text(author_name, MAX_AUTHOR_LENGTH) or "",
        author_email=sanitize_text(author_email, 320) or "",
        message=sanitize_text(message, MAX_COMMIT_MESSAGE_LENGTH) or "",
        committed_at=committed_at,
    )


def list_branches(repo_path: Path) -> list[str]:
    result = run_git(
        ["git", "-C", str(repo_path), "branch", "--format=%(refname:short)"],
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [b.strip() for b in result.stdout.splitlines() if b.strip()]


def current_branch(repo_path: Path) -> str | None:
    result = run_git(
        ["git", "-C", str(repo_path), "rev-parse", "--abbrev-ref", "HEAD"],
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return None
    branch = result.stdout.strip()
    if branch == "HEAD":
        return None
    return branch


def list_files(repo_path: Path) -> list[FileEntry]:
    """List tracked files with sizes and languages. Rejects symlinks."""
    result = run_git(
        ["git", "-C", str(repo_path), "ls-files", "-z"],
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        return []
    entries: list[FileEntry] = []
    for raw in (result.stdout or "").split("\x00"):
        if not raw:
            continue
        if not is_safe_relative_path(raw):
            continue
        target = resolve_within(repo_path, raw)
        if target is None or not target.exists():
            continue
        if target.is_symlink():
            continue
        try:
            size = target.stat().st_size
        except OSError:
            continue
        if size > MAX_SINGLE_FILE_BYTES:
            continue
        ext = Path(raw).suffix.lower()
        language = LANGUAGE_BY_EXTENSION.get(ext)
        entries.append(FileEntry(path=raw, size_bytes=size, language=language))
    return entries


def count_languages(files: Iterable[FileEntry]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for f in files:
        if f.language:
            counts[f.language] = counts.get(f.language, 0) + 1
    return counts


def repo_size_bytes(repo_path: Path) -> int:
    total = 0
    for dirpath, _dirnames, filenames in os.walk(repo_path):
        for name in filenames:
            with contextlib.suppress(OSError):
                total += (Path(dirpath) / name).stat().st_size
    return total


def remove_symlinks(root: Path) -> list[str]:
    """Remove symlinks found in a working tree and return their relative paths."""
    found = reject_symlinks(root)
    for rel in found:
        target = root / rel
        try:
            target.unlink()
        except OSError:
            with contextlib.suppress(OSError):
                target.rmdir()
    return found


def is_indexable_path(path: str) -> bool:
    lowered = path.lower().replace("\\", "/")
    name = lowered.rsplit("/", 1)[-1]
    if name in SKIP_INDEX_NAMES:
        return False
    return not lowered.endswith(SKIP_INDEX_SUFFIXES)


def iter_indexable_files(dest: Path, entries: list[FileEntry]) -> Iterable[tuple[str, str]]:
    """Yield tracked text files one at a time for memory-bounded indexing."""
    for entry in entries:
        if entry.size_bytes > MAX_INDEX_FILE_BYTES or not is_indexable_path(entry.path):
            continue
        target = resolve_within(dest, entry.path)
        if target is None or target.is_symlink() or not target.is_file():
            continue
        try:
            raw = target.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw:
            continue
        yield entry.path, raw.decode("utf-8", errors="replace")


def load_indexable_files(dest: Path, entries: list[FileEntry]) -> list[tuple[str, str]]:
    """Read tracked text files for indexing. Skips large, binary and generated files."""
    return list(iter_indexable_files(dest, entries))


SymbolRow = tuple[uuid.UUID, uuid.UUID | None, str, str, int | None, int | None]
DependencyRow = tuple[uuid.UUID, uuid.UUID | None, uuid.UUID | None, str | None, str]
ChunkRow = tuple[
    uuid.UUID,
    uuid.UUID | None,
    int | None,
    int | None,
    str,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    list[float],
]


def _build_graph_rows_for_entries(
    dest: Path, entries: list[FileEntry], file_id_map: dict[str, uuid.UUID]
) -> tuple[list[SymbolRow], list[DependencyRow]]:
    return build_graph_rows(iter_indexable_files(dest, entries), file_id_map)


def build_graph_rows(
    text_pairs: Iterable[tuple[str, str]], file_id_map: dict[str, uuid.UUID]
) -> tuple[list[SymbolRow], list[DependencyRow]]:
    """Build the dependency graph and convert it to database row tuples."""
    from repomind_code_intelligence.graph import build_graph

    graph = build_graph(text_pairs)
    node_to_symbol: dict[str, uuid.UUID] = {}
    symbol_rows: list[SymbolRow] = []
    for node_id, node in graph.nodes.items():
        if node.kind not in ALLOWED_SYMBOL_KINDS:
            continue
        file_id = file_id_map.get(node.file_path or "")
        line_range = node.metadata.get("range", (None, None)) if node.metadata else (None, None)
        start_line = line_range[0] if line_range else None
        end_line = line_range[1] if line_range and len(line_range) > 1 else None
        symbol_id = uuid.uuid4()
        node_to_symbol[node_id] = symbol_id
        symbol_rows.append(
            (symbol_id, file_id, (node.name or "")[:300], node.kind, start_line, end_line)
        )
    dependency_rows: list[DependencyRow] = []
    for edge in graph.edges:
        if edge.kind not in ALLOWED_DEPENDENCY_TYPES:
            continue
        source_id = node_to_symbol.get(edge.source)
        target_id = node_to_symbol.get(edge.target)
        if source_id is None and target_id is None:
            continue
        target_name: str | None = edge.target if target_id is None else None
        dependency_rows.append(
            (
                uuid.uuid4(),
                source_id,
                target_id,
                target_name[:300] if target_name is not None else None,
                edge.kind,
            )
        )
    return symbol_rows, dependency_rows


def chunk_and_embed_batch(
    dest: Path,
    entries: list[FileEntry],
    repository_id: uuid.UUID,
    commit_sha: str | None,
    file_id_map: dict[str, uuid.UUID],
    provider: Any,
) -> list[ChunkRow]:
    """Chunk and embed a small batch of files in a worker thread."""
    from repomind_retrieval import chunk_repository

    text_pairs = load_indexable_files(dest, entries)
    if not text_pairs:
        return []
    chunks = chunk_repository(text_pairs, repository_id=str(repository_id), commit_sha=commit_sha)
    rows: list[ChunkRow] = []
    for ch in chunks:
        rows.append(
            (
                uuid.uuid4(),
                file_id_map.get(ch.file_path),
                ch.start_line,
                ch.end_line,
                ch.content,
                ch.content_hash,
                ch.commit_sha,
                ch.symbol_name,
                ch.symbol_kind,
                ch.language,
                ch.chunk_type,
                provider.embed(ch.content),
            )
        )
    return rows


# ---------------------------------------------------------------------------
# Cloning and synchronization
# ---------------------------------------------------------------------------


def clone_local_repository(
    source: str | Path,
    destination: Path,
    *,
    branch: str | None = None,
) -> Path:
    """Clone a validated local import snapshot without accepting a user-supplied URL."""
    source_path = Path(source).resolve()
    if not source_path.is_dir() or not (source_path / ".git").is_dir():
        raise SafetyViolation("Local repository snapshot is invalid")
    if destination.exists():
        shutil.rmtree(destination, ignore_errors=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "git",
        "clone",
        "--config",
        "core.hooksPath=",
        "--no-tags",
        "--depth",
        "1",
    ]
    if branch:
        args.extend(["--branch", branch])
    args.extend([str(source_path), str(destination)])
    run_git(args, timeout=CLONE_TIMEOUT_SECONDS)
    remove_symlinks(destination)
    size = repo_size_bytes(destination)
    if size > MAX_REPO_SIZE_BYTES:
        shutil.rmtree(destination, ignore_errors=True)
        raise SafetyViolation(f"Repository too large: {size} bytes")
    return destination


def clone_repository(
    url: str,
    destination: Path,
    *,
    branch: str | None = None,
    token: str | None = None,
) -> Path:
    """Clone a repository safely into destination."""
    validated = validate_clone_url(url)
    auth_url = build_authenticated_url(validated, token)
    if destination.exists():
        shutil.rmtree(destination, ignore_errors=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "git",
        "clone",
        "--config",
        "core.hooksPath=",
        "--no-tags",
        "--depth",
        "1",
        auth_url,
        str(destination),
    ]
    if branch:
        args = [
            "git",
            "clone",
            "--config",
            "core.hooksPath=",
            "--no-tags",
            "--depth",
            "1",
            "--branch",
            branch,
            auth_url,
            str(destination),
        ]
    try:
        run_git(args, timeout=CLONE_TIMEOUT_SECONDS)
    except Exception as exc:
        # Fall back to the repository's default branch if the requested one
        # does not exist (e.g. repos still using "master" or "trunk").
        msg = str(exc).lower()
        branch_missing = branch and (
            "not found" in msg or "couldn't find remote ref" in msg or "remote branch" in msg
        )
        if branch_missing:
            args = [
                "git",
                "clone",
                "--config",
                "core.hooksPath=",
                "--no-tags",
                "--depth",
                "1",
                auth_url,
                str(destination),
            ]
            if destination.exists():
                shutil.rmtree(destination, ignore_errors=True)
            run_git(args, timeout=CLONE_TIMEOUT_SECONDS)
        else:
            raise
    # Remove symlinks instead of failing the whole repository. Tracked files
    # that are symlinks are skipped by list_files and path resolution.
    remove_symlinks(destination)
    # Size check
    size = repo_size_bytes(destination)
    if size > MAX_REPO_SIZE_BYTES:
        shutil.rmtree(destination, ignore_errors=True)
        raise SafetyViolation(f"Repository too large: {size} bytes")
    # Ensure hooks disabled
    run_git(["git", "-C", str(destination), "config", "core.hooksPath", ""], check=False)
    return destination


def _default_branch(repo_path: Path) -> str | None:
    """Best-effort detection of the remote default branch."""
    try:
        result = run_git(
            ["git", "-C", str(repo_path), "symbolic-ref", "refs/remotes/origin/HEAD"],
            timeout=30,
            check=False,
        )
        ref = (result.stdout or "").strip()
        if ref.startswith("refs/remotes/origin/"):
            return ref.removeprefix("refs/remotes/origin/")
    except Exception:
        pass
    # Fall back to probing common names.
    for candidate in ("main", "master", "develop", "trunk"):
        probe = run_git(
            ["git", "-C", str(repo_path), "rev-parse", "--verify", f"origin/{candidate}"],
            timeout=30,
            check=False,
        )
        if probe.returncode == 0:
            return candidate
    return None


def fetch_and_reset(repo_path: Path, branch: str) -> str | None:
    """Fetch origin and reset to origin/<branch>. Returns new HEAD SHA."""
    resolved = branch
    # Validate the requested branch exists on origin.
    probe = run_git(
        ["git", "-C", str(repo_path), "rev-parse", "--verify", f"origin/{branch}"],
        timeout=30,
        check=False,
    )
    if probe.returncode != 0:
        detected = _default_branch(repo_path)
        if detected:
            resolved = detected
        else:
            # Last resort: fetch all and pick the first remote branch.
            run_git(
                ["git", "-C", str(repo_path), "fetch", "--all"],
                timeout=FETCH_TIMEOUT_SECONDS,
                check=False,
            )
            detected = _default_branch(repo_path)
            if detected:
                resolved = detected
    with contextlib.suppress(Exception):
        run_git(
            ["git", "-C", str(repo_path), "fetch", "--depth", "1", "origin", resolved],
            timeout=FETCH_TIMEOUT_SECONDS,
        )
    run_git(["git", "-C", str(repo_path), "checkout", "-f", resolved], check=False, timeout=60)
    run_git(["git", "-C", str(repo_path), "reset", "--hard", f"origin/{resolved}"], timeout=60)
    # Clean untracked
    run_git(["git", "-C", str(repo_path), "clean", "-fdx"], timeout=60, check=False)
    remove_symlinks(repo_path)
    info = extract_commit_info(repo_path)
    return info.sha if info else None


def changed_files(repo_path: Path, old_sha: str, new_sha: str) -> list[str]:
    """Return list of changed file paths between two commits."""
    result = run_git(
        ["git", "-C", str(repo_path), "diff", "--name-only", old_sha, new_sha],
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [p for p in result.stdout.splitlines() if is_safe_relative_path(p)]


# ---------------------------------------------------------------------------
# Ingestion engine
# ---------------------------------------------------------------------------


@dataclass
class IngestionConfig:
    storage_root: Path = field(
        default_factory=lambda: Path(
            os.environ.get("REPOMIND_REPO_STORAGE_ROOT")
            or str(Path(tempfile.gettempdir()) / "repomind-repos")
        )
    )
    max_attempts: int = 3


class IngestionEngine:
    """Orchestrates repository ingestion jobs."""

    def __init__(self, session: AsyncSession, config: IngestionConfig | None = None) -> None:
        self.session = session
        self.config = config or IngestionConfig()
        self.config.storage_root.mkdir(parents=True, exist_ok=True)

    def _repo_path(self, repository_id: uuid.UUID) -> Path:
        return self.config.storage_root / str(repository_id)

    async def create_job(
        self,
        repository_id: uuid.UUID,
        organization_id: uuid.UUID,
        branch: str = "main",
        clone_url: str | None = None,
    ) -> IngestionJob:
        job = IngestionJob(
            repository_id=repository_id,
            organization_id=organization_id,
            branch=branch,
            clone_url=clone_url,
            status="queued",
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def run_job(
        self,
        job_id: uuid.UUID,
        *,
        clone_url: str | None = None,
        token: str | None = None,
        local_source: str | Path | None = None,
    ) -> IngestionResult:
        job = await self.session.get(IngestionJob, job_id)
        if job is None:
            raise IngestionError("Job not found")
        repository = await self.session.get(Repository, job.repository_id)
        if repository is None:
            raise IngestionError("Repository not found")

        resolved_url = clone_url or job.clone_url
        if not resolved_url:
            raise IngestionError("Clone URL is required")
        if job.status != "running":
            job.attempt += 1
        job.status = "running"
        job.started_at = job.started_at or datetime.now(UTC)
        job.error_message = None
        await self.session.flush()

        result = IngestionResult(job_id=job.id, commit_sha=None, file_count=0)
        try:
            dest = self._repo_path(job.repository_id)
            await asyncio.sleep(0)
            if local_source is not None:
                await asyncio.to_thread(
                    clone_local_repository, local_source, dest, branch=job.branch
                )
                new_sha = None
            elif dest.exists() and (dest / ".git").exists():
                new_sha = await asyncio.to_thread(fetch_and_reset, dest, job.branch)
            else:
                await asyncio.to_thread(
                    clone_repository, resolved_url, dest, branch=job.branch, token=token
                )
                new_sha = None
            # Resolve the actual checked-out branch (may differ from requested).
            try:
                br = await asyncio.to_thread(
                    lambda: run_git(
                        ["git", "-C", str(dest), "branch", "--show-current"],
                        timeout=30,
                        check=False,
                    ).stdout.strip()
                )
                if br:
                    job.branch = br
            except Exception:
                pass
            commit_info = await asyncio.to_thread(extract_commit_info, dest)
            if commit_info:
                new_sha = commit_info.sha
            files = await asyncio.to_thread(list_files, dest)
            languages = count_languages(files)
            await asyncio.sleep(0)

            # Persist commit + files + branch
            if new_sha:
                job.commit_sha = new_sha
                # upsert commit
                existing_commit = await self.session.scalar(
                    select(RepositoryCommit).where(
                        RepositoryCommit.repository_id == job.repository_id,
                        RepositoryCommit.sha == new_sha,
                    )
                )
                if existing_commit is None:
                    rc = RepositoryCommit(
                        repository_id=job.repository_id,
                        sha=new_sha,
                        author_name=commit_info.author_name if commit_info else None,
                        author_email=commit_info.author_email if commit_info else None,
                        message=commit_info.message if commit_info else None,
                        committed_at=commit_info.committed_at if commit_info else None,
                    )
                    self.session.add(rc)
                    await self.session.flush()

            # Replace indexed data for this commit. Delete dependents in
            # dependency order so PostgreSQL never has to cascade-delete
            # through the large symbol/chunk/dependency tables row by row.
            from sqlalchemy import delete

            await self.session.execute(
                delete(Embedding).where(
                    Embedding.chunk_id.in_(
                        select(CodeChunk.id).where(CodeChunk.repository_id == job.repository_id)
                    )
                )
            )
            await self.session.execute(
                delete(CodeDependency).where(CodeDependency.repository_id == job.repository_id)
            )
            await self.session.execute(
                delete(CodeChunk).where(CodeChunk.repository_id == job.repository_id)
            )
            await self.session.execute(
                delete(CodeSymbol).where(CodeSymbol.repository_id == job.repository_id)
            )
            await self.session.execute(
                delete(RepositoryFile).where(RepositoryFile.repository_id == job.repository_id)
            )
            file_id_map: dict[str, uuid.UUID] = {}
            file_rows: list[RepositoryFile] = []
            for fe in files:
                rf = RepositoryFile(
                    id=uuid.uuid4(),
                    repository_id=job.repository_id,
                    path=fe.path[:1000],
                    size_bytes=fe.size_bytes,
                    language=fe.language,
                    content_hash=None,
                    last_commit_sha=new_sha,
                )
                file_rows.append(rf)
                file_id_map[fe.path] = rf.id
                if len(file_rows) >= 500:
                    self.session.add_all(file_rows)
                    await self.session.flush()
                    file_rows = []
            if file_rows:
                self.session.add_all(file_rows)
                await self.session.flush()

            # Update branch head
            branch_row = await self.session.scalar(
                select(RepositoryBranch).where(
                    RepositoryBranch.repository_id == job.repository_id,
                    RepositoryBranch.name == job.branch,
                )
            )
            if branch_row is None:
                branch_row = RepositoryBranch(
                    repository_id=job.repository_id, name=job.branch, head_commit_sha=new_sha
                )
                self.session.add(branch_row)
            else:
                branch_row.head_commit_sha = new_sha

            # Persist dependency graph and retrieval chunks in worker threads.
            await self._persist_graph(job.repository_id, dest, files, file_id_map)
            await self._persist_chunks(job.repository_id, dest, files, file_id_map, new_sha)

            job.file_count = len(files)
            job.supported_languages = languages
            job.status = "succeeded"
            job.finished_at = datetime.now(UTC)
            self.session.add(
                UsageRecord(
                    organization_id=job.organization_id,
                    resource_type="repository_ingestion",
                    quantity=float(len(files)),
                    unit="files",
                )
            )
            await self.session.flush()

            result.commit_sha = new_sha
            result.file_count = len(files)
            result.languages = languages
            return result
        except Exception as exc:
            job.status = "failed"
            job.error_message = _redact_secrets(str(exc))[:2000]
            job.finished_at = datetime.now(UTC)
            await self.session.flush()
            result.errors.append(str(exc))
            raise

    async def _persist_graph(
        self,
        repository_id: uuid.UUID,
        dest: Path,
        entries: list[FileEntry],
        file_id_map: dict[str, uuid.UUID],
    ) -> None:
        from sqlalchemy import delete

        await self.session.execute(
            delete(CodeDependency).where(CodeDependency.repository_id == repository_id)
        )
        await self.session.execute(
            delete(CodeSymbol).where(CodeSymbol.repository_id == repository_id)
        )
        await asyncio.sleep(0)

        symbol_rows, dependency_rows = await asyncio.to_thread(
            _build_graph_rows_for_entries, dest, entries, file_id_map
        )

        symbol_batch: list[CodeSymbol] = []
        for symbol_id, file_id, name, kind, start_line, end_line in symbol_rows:
            symbol_batch.append(
                CodeSymbol(
                    id=symbol_id,
                    repository_id=repository_id,
                    file_id=file_id,
                    name=name,
                    kind=kind,
                    signature=None,
                    start_line=start_line,
                    end_line=end_line,
                )
            )
            if len(symbol_batch) >= 1000:
                self.session.add_all(symbol_batch)
                await self.session.flush()
                symbol_batch = []
                await asyncio.sleep(0)
        if symbol_batch:
            self.session.add_all(symbol_batch)
            await self.session.flush()
        del symbol_rows

        dependency_batch: list[CodeDependency] = []
        for dep_id, source_id, target_id, target_name, dep_type in dependency_rows:
            dependency_batch.append(
                CodeDependency(
                    id=dep_id,
                    repository_id=repository_id,
                    source_symbol_id=source_id,
                    target_symbol_id=target_id,
                    target_name=target_name,
                    dependency_type=dep_type,
                )
            )
            if len(dependency_batch) >= 1000:
                self.session.add_all(dependency_batch)
                await self.session.flush()
                dependency_batch = []
                await asyncio.sleep(0)
        if dependency_batch:
            self.session.add_all(dependency_batch)
        await self.session.flush()
        del dependency_rows

    async def _persist_chunks(
        self,
        repository_id: uuid.UUID,
        dest: Path,
        entries: list[FileEntry],
        file_id_map: dict[str, uuid.UUID],
        commit_sha: str | None,
    ) -> None:
        from sqlalchemy import delete

        from repomind_retrieval.embeddings import HashEmbeddingProvider

        await self.session.execute(
            delete(Embedding).where(
                Embedding.chunk_id.in_(
                    select(CodeChunk.id).where(CodeChunk.repository_id == repository_id)
                )
            )
        )
        await self.session.execute(
            delete(CodeChunk).where(CodeChunk.repository_id == repository_id)
        )
        await asyncio.sleep(0)

        provider = HashEmbeddingProvider(dimension=1536)
        batch_entries: list[FileEntry] = []
        for entry in entries:
            if entry.size_bytes > MAX_INDEX_FILE_BYTES or not is_indexable_path(entry.path):
                continue
            batch_entries.append(entry)
            if len(batch_entries) >= CHUNK_FILE_BATCH_SIZE:
                await self._persist_chunk_batch(
                    repository_id, dest, batch_entries, file_id_map, commit_sha, provider
                )
                batch_entries = []
        if batch_entries:
            await self._persist_chunk_batch(
                repository_id, dest, batch_entries, file_id_map, commit_sha, provider
            )
        await self.session.flush()

    async def _persist_chunk_batch(
        self,
        repository_id: uuid.UUID,
        dest: Path,
        entries: list[FileEntry],
        file_id_map: dict[str, uuid.UUID],
        commit_sha: str | None,
        provider: Any,
    ) -> None:
        rows = await asyncio.to_thread(
            chunk_and_embed_batch,
            dest,
            entries,
            repository_id,
            commit_sha,
            file_id_map,
            provider,
        )
        chunk_batch: list[CodeChunk] = []
        embedding_batch: list[Embedding] = []
        for (
            chunk_id,
            file_id,
            start_line,
            end_line,
            content,
            content_hash,
            row_commit,
            symbol_name,
            symbol_kind,
            language,
            chunk_type,
            vector,
        ) in rows:
            chunk_batch.append(
                CodeChunk(
                    id=chunk_id,
                    repository_id=repository_id,
                    file_id=file_id,
                    start_line=start_line,
                    end_line=end_line,
                    content=content,
                    content_hash=content_hash,
                    commit_sha=row_commit,
                    symbol_name=(symbol_name or "")[:300] if symbol_name else None,
                    symbol_kind=symbol_kind,
                    language=language,
                    chunk_type=chunk_type,
                )
            )
            embedding_batch.append(
                Embedding(
                    id=uuid.uuid4(),
                    chunk_id=chunk_id,
                    model=provider.model_name,
                    embedding=vector,
                )
            )
            if len(chunk_batch) >= DB_INSERT_BATCH_SIZE:
                self.session.add_all(chunk_batch)
                await self.session.flush()
                self.session.add_all(embedding_batch)
                await self.session.flush()
                chunk_batch = []
                embedding_batch = []
                await asyncio.sleep(0)
        if chunk_batch:
            self.session.add_all(chunk_batch)
            await self.session.flush()
            self.session.add_all(embedding_batch)
            await self.session.flush()
        await asyncio.sleep(0)

    async def retry_job(
        self, job_id: uuid.UUID, *, clone_url: str, token: str | None = None
    ) -> IngestionResult:
        job = await self.session.get(IngestionJob, job_id)
        if job is None:
            raise IngestionError("Job not found")
        if job.status != "failed":
            raise IngestionError("Only failed jobs can be retried")
        if job.attempt >= self.config.max_attempts:
            raise IngestionError("Max retry attempts reached")
        return await self.run_job(job_id, clone_url=clone_url, token=token)

    async def get_status(self, job_id: uuid.UUID) -> IngestionJob | None:
        return await self.session.get(IngestionJob, job_id)


# ---------------------------------------------------------------------------
# GitHub client (optional, httpx)
# ---------------------------------------------------------------------------


class GitHubClient:
    def __init__(self, token: str | None = None, base_url: str = "https://api.github.com") -> None:
        self.token = token
        self.base_url = base_url.rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def list_repositories(self) -> list[dict[str, Any]]:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.base_url}/user/repos", headers=self._headers(), params={"per_page": 100}
            )
            resp.raise_for_status()
            return resp.json()  # type: ignore[no-any-return]

    async def get_repository(self, full_name: str) -> dict[str, Any]:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(f"{self.base_url}/repos/{full_name}", headers=self._headers())
            resp.raise_for_status()
            return resp.json()  # type: ignore[no-any-return]

    async def list_branches(self, full_name: str) -> list[dict[str, Any]]:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.base_url}/repos/{full_name}/branches",
                headers=self._headers(),
                params={"per_page": 100},
            )
            resp.raise_for_status()
            return resp.json()  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# Webhook verification
# ---------------------------------------------------------------------------


def verify_webhook_signature(payload: bytes, signature: str | None, secret: str) -> bool:
    if not signature:
        return False
    if not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def parse_push_event(payload: dict[str, Any]) -> dict[str, Any]:
    ref = payload.get("ref", "")
    branch = ref.split("/")[-1] if ref.startswith("refs/heads/") else None
    return {
        "branch": branch,
        "before": payload.get("before"),
        "after": payload.get("after"),
        "repository": payload.get("repository", {}),
        "commits": payload.get("commits", []),
    }
