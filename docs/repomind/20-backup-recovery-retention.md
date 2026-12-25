# 20. Backup, Recovery and Data Retention

## 1. Scope

This document covers backup and recovery procedures and data retention policies for
the RepoMind PostgreSQL data layer, including pgvector embeddings and the
repository/service layers built on top of it.

## 2. Backup Strategy

### 2.1 PostgreSQL

- Use `pg_basebackup` or a managed snapshot for physical backups at least daily.
- Use `pg_dump` (custom format, `-Fc`) for logical backups of the RepoMind
  database on a schedule (daily) and before every migration.
- Back up WAL archives continuously (PITR) with a retention of 7 days minimum.
- Store backups in a separate region/account from the primary database.
- Encrypt backups at rest (AES-256) and in transit (TLS).

### 2.2 Object storage (artifacts)

- Versioning must be enabled on the artifact bucket.
- Cross-region replication for disaster recovery.
- Lifecycle rules move cold artifacts to cheaper storage after 30 days.

### 2.3 Consistency requirement

A database restore without matching artifacts is not a valid restore. Backups of
PostgreSQL and object storage must be taken with aligned timestamps and restored
together. Record the backup correlation ID in the runbook.

## 3. Recovery Procedures

### 3.1 Point-in-time recovery (PITR)

1. Stop application traffic (scale API/workers to zero).
2. Restore the base backup to a new cluster.
3. Replay WAL to the target timestamp.
4. Restore matching object-storage snapshot.
5. Run `alembic upgrade head` if schema is behind.
6. Verify with smoke tests (health, auth, a sample repository read).
7. Re-point application configuration and resume traffic.

### 3.2 Logical restore

1. Create an empty database.
2. `pg_restore -d repomind backup.dump`.
3. Restore object storage to the matching prefix.
4. Run migrations and verify.

### 3.3 Verification

- `pg_restore --list` must succeed.
- Row counts for core tables must match the backup manifest.
- Embedding counts and a sample vector search must return results.
- Audit log chain integrity check (no gaps in sequence where applicable).

## 4. Data Retention Policies

| Data class | Retention | Mechanism |
| --- | --- | --- |
| Users / organizations | Until account deletion request | Soft delete + purge job |
| Organization memberships | Until removal | Hard delete on removal |
| Projects / repositories | Until soft-deleted + 30 days | Soft delete (`deleted_at`) + purge |
| Repository files / symbols / chunks / embeddings | Until snapshot pruned | Cascade on snapshot deletion |
| Agent runs and children | 90 days after completion | Cascade purge in batches |
| Agent messages | 90 days after run completion | Cascade with run |
| Agent memory (candidate) | 30 days | Expiry + purge |
| Agent memory (active) | Until retired/rejected | Manual + purge |
| Investigations / bug reports / patches | 180 days after closure | Soft delete + purge |
| Test runs / results | 90 days | Cascade purge |
| Security findings | 365 days after resolution | Soft delete + purge |
| Usage records | 365 days | Time-based partition purge |
| Audit logs | 365 days (longer under legal hold) | Append-only, purge by policy |
| Notifications | 30 days after read or 90 days unread | Soft delete + purge |
| Model configurations | Until removed | Hard delete |
| Embeddings / vectors | Tied to chunk lifecycle | Cascade on chunk deletion |

## 5. Soft Deletion

Entities that support soft deletion expose a `deleted_at` timestamp:
Organization, Workspace, Repository, Project, Investigation, BugReport, CodePatch,
SecurityFinding, AgentRun, RepositoryFile, Notification. Soft-deleted rows are
excluded from default queries; pass `include_deleted=True` to include them.
A background purge job hard-deletes soft-deleted rows past the retention window.

## 6. Purge Procedures

- Purge runs in batched transactions (e.g. 1000 rows) to avoid long locks.
- Use foreign-key cascades for run-owned children inside a single transaction.
- Snapshot pruning keeps the active snapshot, the last two ready predecessors
  and any snapshot pinned by a retained run or active memory.
- Organization deletion disables access, cancels active work, then purges by
  domain, finishing with artifacts. Steps are idempotent and resumable.

## 7. Migration Safety

- Always take a logical backup before running migrations.
- Migrations follow expand-contract; large index builds and HNSW changes run
  as maintenance jobs with progress and a pause switch, never blocking API
  startup.
- Test migrations against a restored copy of production before applying.

## 8. Monitoring

- Alert on backup job failures and age of last successful backup (>25 hours).
- Alert on purge job failures and growing soft-deleted row counts.
- Track embedding/vector index size and query latency.
PY
