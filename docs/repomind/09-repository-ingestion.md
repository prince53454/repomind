# 09. Repository Ingestion Architecture

| Field | Value |
| --- | --- |
| Status | Planned design. No fetcher, parser or indexer exists. |
| Version | 0.1 |
| Scope | Validating sources, fetching code, building immutable snapshots, scanning, limits, incremental refresh and recovery |
| Related | [03 System Architecture](03-system-architecture.md), [07 Data Model](07-data-model.md), [10 Parsing](10-parsing-and-dependency-analysis.md), [13 Security](13-execution-security.md) |

## 1. Goals

1. Turn one Git commit into a safe, immutable, repeatable snapshot.
2. Never let hostile repository content reach internal services, secrets or
   the host.
3. Make first indexing complete and observable, and later refreshes cheaper by
   reusing unchanged parse and embedding work.
4. Never replace a good active snapshot with a partial or failed one.
5. Keep every stage retryable without duplicate rows or artifacts.

## 2. Ingestion stages

```mermaid
flowchart LR
    V[validate] --> F[fetch]
    F --> I[inventory and limits]
    I --> S[secret scan]
    S --> P[parse]
    P --> L[resolve links]
    L --> E[chunk and embed]
    E --> Z[finalize]
    Z --> R[(ready snapshot)]
    Z -.->|any stage fails| X[(failed snapshot; old stays active)]
```

Each stage belongs to a Celery task. Stages write durable state so a retry can
continue safely. A snapshot status moves `pending -> processing -> ready` or
`failed`/`cancelled`. The `ingestion_jobs.stage` column and per-stage records
show progress. Percent progress is an estimate, never a promise.

### 2.1 Validate

- Check organization role and repository state.
- Parse the URL. v1 allows `https` only. SSH, `git://`, `file://`, local paths
  and embedded user-info passwords are rejected.
- Resolve the host and reject every address that is loopback, private,
  link-local, multicast, unspecified, documentation-only or a known cloud
  metadata address. The server also checks the connected peer address to
  reduce DNS rebinding risk.
- Redirects are limited. Every redirect target goes through the same checks.
- An optional operator allowlist can permit an internal Git host. Without that
  explicit entry, private addresses are blocked.
- Select the credential and check it is active. Credentials are decrypted only
  in the fetcher process for the duration of the fetch.
- Enforce repository-level limits before work starts: max concurrent syncs,
  max packed size, max files and max path length.

Failure codes: `source_invalid`, `source_blocked`, `credential_missing`,
`credential_revoked`, `sync_in_progress`.

### 2.2 Fetch

Fetching runs in a dedicated ingest worker pool. This pool has egress only to
validated Git hosts, no Docker socket, no model keys and a restricted database
role.

Hardening rules:

- Use Git with terminal prompts disabled, system and global config ignored,
  hooks directory pointed at an empty directory, credential helper disabled and
  submodule recursion disabled.
- Skip LFS content. LFS pointer files are treated as small text files; LFS
  objects are never fetched.
- Do not fetch tags unless needed for the selected ref. Fetch a single branch
  or tag at depth 1 by default. Full history is not required for v1
  correctness. Blame and commit-history tools are not v1 features.
- If a full commit SHA is supplied, fetch that commit directly when the remote
  permits it. Otherwise fetch the default branch with enough depth to find the
  commit, under a size and time limit. If it cannot be found, fail with
  `ref_not_found`.
- Run the fetch in a fresh per-attempt temporary directory with a strict size
  quota. Do not write credentials into `.git/config` or remote URLs in a form
  that survives the process. Use an ephemeral credential helper or HTTP header
  that is never logged.
- Verify the resulting commit SHA. Resolve the ref to an exact commit; never
  index a moving ref as a snapshot identity.
- Enumerate files from the Git tree. Do not check out symlinks or follow them.
  Symlinks are recorded with inclusion `skipped_symlink` and skip reason
  `symlink`, and are never read outside the tree. Submodule entries are
  recorded with inclusion `skipped_submodule` and skip reason `submodule`.
- Write a reproducible archive for the snapshot. The archive contains included
  files only, with stable ordering and normalized file times. Store it in
  object storage via an artifact row keyed by organization and snapshot.
- Compute the manifest from tree entries: path, blob SHA, size class, mode and
  symlink/submodule flags.

Failure codes: `auth_failed`, `fetch_failed`, `ref_not_found`,
`source_blocked`, `repo_too_large`, `fetch_timeout`.

A shallow fetch means commit history is not used for ranking, blame or root
cause claims. The agent tool list in [05 AI Architecture](05-ai-architecture.md)
does not include blame. If commit history is added later, it must be a new
explicit capability with its own limits.

### 2.3 Inventory and limits

The inventory stage turns the tree manifest into `files` rows and chooses what
to include. Defaults are configurable by the operator and may be lowered per
organization.

| Control | Default | Behavior when exceeded |
| --- | --- | --- |
| Packed repository size | 1 GB | Fail the snapshot with `repo_too_large`. |
| File count in tree | 200,000 | Fail with `too_many_files`. |
| Included file size | 1 MB per text file | Skip the file with `skipped_large`. |
| Total included text bytes | 256 MB | Fail the snapshot with `content_too_large`; raise the limit only with more worker capacity. |
| Path length | 512 characters | Skip with inclusion `skipped_path` and skip reason `path_too_long`; fail if many files are affected. |
| Path depth | 64 segments | Skip with inclusion `skipped_path` and skip reason `path_too_deep`. |
| Target repository size | 250k tracked LOC | Soft envelope warning. Snapshots still index if under hard limits, but UI marks the repository above the validated envelope. |

Policy inputs:

- Built-in ignore rules for `.git`, dependency caches, build output and editor
  data.
- Repository `.gitignore` rules. RepoMind does not run arbitrary ignore
  scripts or external filter commands.
- Built-in detection for vendored trees (`vendor/`, `node_modules/`, virtual
  environments, third-party bundles), generated files (common suffixes,
  generated headers, minified assets) and lockfiles. Generated and vendored
  files are skipped from retrieval by default but remain in the manifest.
- Binary detection by NUL bytes or known binary extensions. Binary files are
  recorded with `skipped_binary` and no content.
- Source files over the size limit are skipped with no chunks. A small
  filename-only manifest entry remains for listing.
- Text files in supported languages go to parsing. Text documentation and
  config files such as Markdown, YAML, TOML, JSON and requirements files get
  redacted text chunks without symbols. Unknown text languages get fallback
  chunks with low confidence. Files skipped for secrets never get chunks.

Every skip is recorded with a safe reason. The snapshot stats show counts per
reason so users can tell what is missing from the index.

### 2.4 Secret scan

Secret scanning runs on raw included bytes before parsing, chunking, embedding
or object archive upload.

- Use an open-source scanner ruleset pinned to a known version, including
  private key blocks, common cloud and Git tokens, database URLs with
  credentials, high-entropy assignments in configuration files and known
  provider formats.
- A high-confidence match excludes the whole file from the archive and index.
  The manifest records the path and rule ID only. The matched value is never
  stored, hashed into a retrievable field, logged or shown.
- A lower-confidence match in a comment or documentation file replaces the
  matched span with a fixed marker before storage. The original span is not
  kept.
- Scan results are recorded as counts and rule IDs, not excerpts.
- A scanner failure fails the snapshot. It never silently skips scanning.
- Secret scanning runs again on normalized chunks, patches generated by agents,
  test content, logs before artifact upload, and outbound model requests.

This is detection, not proof. Repositories can contain secrets in forms the
rules miss. The sandbox still blocks network and host secret access, and
hosted models remain off by default.

### 2.5 Parse and link

Parse details are in
[10 Parsing and Dependency Analysis](10-parsing-and-dependency-analysis.md).

- Parsing runs per file in worker child processes with memory and time limits.
  A parser crash marks that file `parse_failed` and keeps a fallback text
  chunk; it does not crash the worker.
- Outputs are symbols, parse facts, chunks and errors. Raw parse trees are not
  stored long-term. Parse facts are a compact per-file JSON record of imports,
  call sites, inheritance and references. They are stored as a
  content-addressed object under the organization prefix, with the hash on the
  file row. This lets the link stage recompute edges for the whole snapshot
  without re-parsing unchanged files.
- Link resolution runs after all files are parsed. It resolves imports across
  the snapshot, builds call and inheritance edges, links tests and config files,
  and assigns source and confidence.
- The resolver runs across the whole snapshot so unchanged files get correct
  edges to changed files. This costs more CPU than parsing alone but avoids
  stale graph links.

### 2.6 Chunk and embed

Chunking is code-aware and described in
[11 Hybrid Retrieval](11-hybrid-retrieval.md).

- Build chunks from symbols, blocks, tests, configs and fallback text. Add a
  header with path, symbol and imports when it improves retrieval. Store line
  ranges from the original file.
- Compute `content_sha256`. Reuse vectors from a previous snapshot when
  content hash, chunker version and embedding model all match. Copy the vector
  value into the new chunk row. Vectors are organization-scoped data; they are
  never shared across organizations.
- Send uncached chunks to the model gateway in bounded batches with a token
  limit, retry policy and global concurrency limit. Local embeddings are the
  default. If hosted embeddings are disabled, only the local route is used.
- Enforce per-chunk token limits. Split oversized chunks before embedding.
- A failed batch is retried. If embedding still fails, the snapshot fails and
  the previous ready snapshot stays active. There is no partially embedded
  `ready` state.

### 2.7 Finalize

Finalize runs in one short transaction plus artifact checks:

1. Verify all required stages completed and counts are consistent.
2. Verify every included parsable chunk has a vector with the snapshot's
   current `embedding_model`, unless the organization allows lexical-only
   indexing. Lexical-only snapshots are marked degraded and cannot serve
   hybrid mode as fully ready.
3. Verify the archive exists, its hash matches, and it contains no excluded
   secret file.
4. Mark the snapshot `ready`, set it as the repository's active snapshot and
   append audit data if needed.
5. Schedule pruning of older snapshots that are not pinned by retained runs or
   memory provenance.

Before finalize commits, retrieval and run creation see only the old active
snapshot. After it commits, new runs and searches use the new snapshot. Runs
already in flight keep their pinned snapshot.

## 3. Snapshot identity and reuse

A snapshot is identified by `(repository_id, commit_sha, pipeline_version)`.
`pipeline_version` hashes the parser set, chunker version, edge builder version
and schema version relevant to index shape. The embedding model is stored
separately because it can be changed with a reindex.

- A sync for a commit and pipeline version that already has a ready snapshot
  returns that snapshot and does not create a duplicate.
- A sync for a known failed snapshot creates a new attempt for the same row if
  the ref is unchanged, or a new snapshot if the commit or pipeline differs.
- A parser, chunker or edge-builder change requires a new `pipeline_version`
  and a reindex job. Old snapshots keep using their original version.
- An embedding model change requires a new snapshot with the new model. The
  old snapshot stays queryable with its old model. Queries against a snapshot
  use that snapshot's model only.

## 4. Incremental refresh

Incremental refresh is the default when a previous ready snapshot exists.

```text
previous ready snapshot (same repository)
        |
        v
compare previous manifest with new tree manifest by path and content hash
        |
        +--> unchanged content ---> reuse parse outputs, chunks and vectors
        +--> changed or added ----> parse, chunk, embed
        +--> deleted ------------> omit
        +--> new path with same content but path-sensitive imports
        |                         parse again (module name may depend on path)
        v
resolve graph links across the full new snapshot
        |
        v
copy unchanged chunks and chunk vectors into new snapshot rows; embed only new content
```

Rules:

- Parse outputs are snapshot-scoped. Reuse is copy-on-write: rows are inserted
  for the new snapshot with new IDs. Old snapshot rows stay unchanged.
- A file is parse-reusable only if content hash, language, parser version and
  path are unchanged. Path-sensitive languages such as Python and TypeScript
  require reparse when the path changes.
- A chunk is vector-reusable only if its content hash, chunker version and
  embedding model match a chunk from an organization-owned previous snapshot.
- Chunk rows are rebuilt from reused parse outputs or copied with new IDs.
  Edge resolution always runs for the full snapshot so changed imports and
  cross-file calls are correct.
- Fall back to a full rebuild when:
  - There is no previous ready snapshot.
  - Pipeline version or embedding model changed.
  - More than 60% of included files changed, or the changed count is small
    enough that reuse saves little.
  - The previous snapshot fails a consistency check, such as missing chunks or
    vectors.
  - The user requested `mode: full`.
- The snapshot report records reused file count, reused chunk count, new
  embeddings and the fallback reason, if any.
- Incremental refresh must not fetch Git history between the two commits. The
  manifests are compared directly.

The trade-off is accepted: reusing parse outputs requires copying rows into
every new snapshot, which uses more database storage than a fully normalized
versioned store. It keeps queries snapshot-scoped and immutable. Pruning old
snapshots bounds storage.

## 5. Idempotency, leases and recovery

| Mechanism | Rule |
| --- | --- |
| Active sync lock | Partial unique index on snapshots allows one `pending` or `processing` snapshot per repository. The API returns 409 for a second sync. |
| Job lease | The ingest worker leases the ingestion job with a heartbeat. A stale running job is re-enqueued by the reconciler after lease expiry. |
| Stage writes | Each stage writes with deterministic keys, such as `(snapshot_id, path)` for files and `(snapshot_id, file_id, ordinal)` for chunks. Retries upsert the same logical records or replace the stage's rows in a transaction. |
| Temporary files | Each attempt uses a fresh worker temp directory. It is always removed on success, failure, timeout or cancellation. |
| Archives | A new archive artifact is written under a unique key. Finalization points the snapshot at one verified artifact and marks any abandoned attempt artifact for deletion. |
| Embedding calls | Repeating a batch is safe. Embeddings are deterministic for the same model and input in practice, but the pipeline accepts any returned vector and writes it once at finalize of the embed stage. |
| Failure | A failed snapshot records the failing stage and safe error. The old active snapshot remains. Retrying creates or resumes a job without exposing partial rows. |
| Cancellation | Cancellation sets a flag checked at stage boundaries and inside parse and embed loops. Completed stages are kept; the snapshot is marked `cancelled`. A later sync may reuse a cancelled snapshot's completed stage outputs only through a new attempt that verifies them. |

Incremental pruning of a failed new snapshot must not delete rows the previous
snapshot still uses. Because rows are snapshot-scoped, deletion is safe by
snapshot ID.

## 6. Isolation of untrusted ingestion work

- Ingest workers have no Docker socket, no model provider keys, no Git
  credentials for other organizations and a database role limited to their
  schema operations and the current tenant context.
- Fetch egress is restricted to validated Git hosts. Index workers need
  database, object storage and model gateway access only, not internet egress.
- Git runs as a non-root user in a container with a read-only root filesystem
  and a writable temp volume quota. Hooks, filters, submodules and LFS smudge
  are disabled so repository-controlled programs do not execute during fetch.
- Tree-sitter parsers are native code. Parsing runs in a child process with CPU,
  memory and wall-time limits, and a crash is contained to the file. A worker
  process that crashes is restarted by the process manager.
- Archive extraction is not used. Files are streamed from the Git tree or
  archive with explicit size limits and path normalization; absolute paths,
  `..` segments and device files are rejected.
- Uploaded repository content is untrusted. No ingestion path renders HTML or
  executes repository scripts, tasks, Makefiles, npm hooks or setup files.
- Dependencies are never installed during ingestion. Dependency discovery only
  reads manifest and lock files.

## 7. Observability and reporting

The ingestion job records per-stage:

- Start and end time, status, attempt count and error code.
- Counts: files seen, included, skipped by reason, parsed, parse errors,
  symbols, chunks, new embeddings, reused embeddings, edges by type.
- Data volume: archive bytes, included text bytes, tokens embedded.
- Resource use: worker seconds, peak parse child memory.

The snapshot detail API returns the stage list, counts and safe errors. The UI
index page shows a progress view and a skip report. Metrics and traces use the
same snapshot and job IDs. Logs never include file content or credential
values.

## 8. Failure handling summary

| Failure | Snapshot result | Active snapshot | Recovery |
| --- | --- | --- | --- |
| Invalid or blocked URL | `failed` before row work | Unchanged | Fix URL or allowlist and retry. |
| Authentication failed | `failed` | Unchanged | Update or rotate credential and retry. |
| Fetch timeout or network error | `failed` after retry policy | Unchanged | Retry sync. |
| Repository over hard limit | `failed` | Unchanged | Raise operator limit or use a smaller repository. |
| Secret scanner error | `failed` | Unchanged | Fix scanner service and retry; do not bypass scanning. |
| Parser worker crash | File `parse_failed`, snapshot can continue | Unchanged until finalize | File gets fallback chunk and low-confidence flag. |
| Embedding service unavailable | `failed` after retries | Unchanged | Retry sync; cached chunks and parses can be reused if safe. |
| Finalize invariant fails | `failed` | Unchanged | Investigate error code, then retry full build. |
| Worker crash mid-stage | `processing` until lease expiry | Unchanged | Reconciler requeues; retry resumes or restarts the stage. |
| User cancels | `cancelled` | Unchanged | Start a new sync. |

## 9. Acceptance checks

1. A canary secret planted in a tracked file never appears in files with
   chunks, vectors, logs, events, artifacts or model requests.
2. A repository with a symlink to `/etc/passwd`, a submodule, an LFS pointer
   and a binary file indexes without reading or executing any of them.
3. A Git URL that resolves to `127.0.0.1`, `169.254.169.254` or a private
   address is rejected before any connection is made.
4. A server that redirects from an allowed host to a blocked address is
   rejected at the redirect.
5. Re-running the same fetch stage three times leaves the same row counts and
   one usable archive.
6. A failed refresh leaves the previous snapshot active and searchable.
7. An incremental refresh of one changed file embeds only chunks for that file
   and records the reuse counts.
8. A path-only rename in Python re-parses the file and updates import edges.
9. Killing an index worker during embedding leads to recovery without
   duplicate chunks or a `ready` snapshot with missing vectors.
10. A snapshot over the file or size limit fails with the documented code and
    leaves no partial retrieval results.
11. The 100k-LOC benchmark meets the ingestion target in requirement
    NFR-PERF-5 on reference profile B, or the target is revised with recorded
    evidence.
