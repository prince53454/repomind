# RepoMind Build Status

| Field  | Value                                                     |
| ------ | --------------------------------------------------------- |
| Date   | 2026-12-25                                                |
| Build  | Integrated platform (API, web, workers, domain packages)  |
| Status | Runs locally with PostgreSQL/pgvector and Redis in Docker |

## What is implemented

| Area            | What exists                                                                                                                                                                                                                                                                               |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth            | Register, login, email verification token, password reset, refresh with rotated HttpOnly cookie, CSRF cookie, Bearer access tokens, account profile, rate limiting, audit log                                                                                                             |
| Organizations   | Organizations, memberships and roles, workspaces, repositories, repository permissions                                                                                                                                                                                                    |
| Ingestion       | Safe Git clone and fetch, UTF-8 handling, symlink removal, size checks, bounded text indexing (2 MiB per file, lock/minified files skipped), off-loop Git/graph/chunk/embedding work, batched persistence of files, symbols, dependencies, chunks and embeddings, webhook signature check |
| Background jobs | Database-backed ingestion worker with row claiming, stale job recovery, graceful cancellation requeue, and background ingestion mode (`background: true`)                                                                                                                                 |
| Retrieval       | Hybrid lexical/BM25/vector search with per-repository cached sparse index; long issue-style queries select rare corpus terms, normalize BM25 per query, use term coverage and mention-based reranking; index build and search run off the event loop                                      |
| Repository APIs | Overview, languages, symbol kinds, dependency types, commits, ingestion jobs, file listing with path filter and pagination, bounded/filterable symbols and graph endpoints with server-side pagination (`/symbols/paged`)                                                                 |
| Debugging       | Investigations with cited retrieval evidence collected from indexed code                                                                                                                                                                                                                  |
| Repairs         | Bug reports and proposed patches with approval/rejection status transitions                                                                                                                                                                                                               |
| Agents          | Retrieval analyst runs with stored tasks, messages, and path/line citations                                                                                                                                                                                                               |
| Security        | Deterministic scanner for secrets, unsafe execution, weak crypto and similar patterns, with finding status updates; scan runs off the event loop; findings capped at 500                                                                                                                  |
| Test lab        | Safe static Python syntax checks (cap 300 files) and test-file discovery (cap 100) stored as test runs; repository tests are marked not executed                                                                                                                                          |
| Analytics       | Aggregate counts and usage records from the database                                                                                                                                                                                                                                      |
| Web             | Live views for dashboard, repositories, repository detail, workspace (server-side symbol paging and filtering), debugging, repairs, agents, test lab, knowledge, analytics, security, settings, and auth flows                                                                            |
| Workers         | Celery app with `repomind.noop` and `repomind.echo` verification tasks                                                                                                                                                                                                                    |
| Evaluation      | Reproducible SWE-bench Verified retrieval and CodeSearchNet sample harnesses under `scripts/eval/`                                                                                                                                                                                        |

## Checks observed on this machine

| Check                                                    | Result                                                              |
| -------------------------------------------------------- | ------------------------------------------------------------------- |
| Python tests (`pytest -q`)                               | 174 passed, 1 skipped (symlink test not supported on Windows)       |
| Python lint (`ruff check apps packages workers scripts`) | Passed                                                              |
| Python types (`mypy packages apps/api workers`)          | Passed, 127 source files                                            |
| Web typecheck (`npm run typecheck`)                      | Passed                                                              |
| Web lint (`npm run lint`)                                | Passed, 2 hook dependency warnings in `use-api.ts`                  |
| Web tests (`npm run test`)                               | 11 passed                                                           |
| Web build (`npm run build`)                              | Passed                                                              |
| Alembic upgrade head                                     | Applied through `0006_job_clone_url` on PostgreSQL 16 with pgvector |
| API readiness                                            | HTTP 200, database and Redis up                                     |

## Heavy repository checks observed

| Repository                     | Result                                                                                                                                                                                                                                                                                                                 |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `django/django` (`main`)       | 250.8 s background ingestion; 7,109 files, 46,845 symbols, 190,037 dependencies, 54,444 chunks; API readiness stayed responsive (max 1.12 s); first search 16.6–21.7 s (index build), cached search ~0.5 s; security scan 23.4 s (141 findings, 105 high); bounded symbols call 0.14 s                                 |
| `sympy/sympy` (`master`)       | 358.4 s background ingestion; 2,098 files, 42,595 symbols, 397,336 dependencies, 46,183 chunks; API readiness stayed responsive (max 1.21 s); first search 14.7–17.1 s, cached search 0.44–0.55 s; security scan 22.3–27.5 s (325 findings, 322 high, mostly dynamic `exec`/`eval` signals); paged symbols 0.21–0.27 s |
| API memory during heavy search | ~750 MB with one large repository index; ~1.1 GB with two cached indexes                                                                                                                                                                                                                                               |

Large search payload and ORM issues fixed after the first heavy run: sparse hash embeddings replaced dense 1,536-float vectors per chunk, index loading uses a lightweight column query, result objects are built only for a shortlist, and the `/symbols` and `/graph` endpoints are bounded with pagination.

## Retrieval benchmark checks observed

| Benchmark                            | Sample                                           | Result                                                                   | Scope                                                                                                                   |
| ------------------------------------ | ------------------------------------------------ | ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| SWE-bench Verified (`django/django`) | 20 instances                                     | File Recall@5 0.600, Recall@10 0.650, MRR@10 0.448; median search 0.55 s | Issue text searched against the ingested `main` snapshot; gold files from `patch`. Does not apply patches or run tests. |
| SWE-bench Verified (`sympy/sympy`)   | 15 instances                                     | File Recall@5 0.800, Recall@10 0.867, MRR@10 0.643; median search 0.63 s | Same retrieval-only scope; ingested `master` snapshot.                                                                  |
| CodeSearchNet Python                 | 300 sampled test functions, 30 docstring queries | Recall@1 0.833, Recall@5 0.967, Recall@10 0.967, MRR@10 0.884            | Sampled slice with the offline hash embedding provider, not a trained neural model or the full corpus.                  |

Before the long-query retrieval fix, the SWE-bench Verified Django sample scored Recall@5 0.050, Recall@10 0.100 and MRR@10 0.031.

## End-to-end checks observed

- Ingested `pallets/itsdangerous`, `fastapi/fastapi`, `gin-gonic/gin`, `django/django`, `sympy/sympy` and `octocat/Hello-World`; searched, browsed symbols, and viewed repository overviews.
- Background ingestion worker completed queued jobs, including heavy repositories, while readiness checks stayed responsive.
- Investigation analysis returned 8 cited code matches from the FastAPI repository.
- Retrieval analyst agent completed with two messages and citation output.
- Security scans ran on FastAPI, Gin, Django and SymPy; findings were returned with severity counts and status updates.
- Static verification parsed 300 Python files in FastAPI with 0 failures; 101 discovered test files were marked not executed.
- Repository detail, debugging, and security pages rendered live data in the browser.

## Known limits

- Live LLM provider calls are not verified in the API; agent endpoints currently run deterministic retrieval analysis. Provider gateway behavior is covered by tests with fake providers.
- The API runs ingestion through its database-backed worker. Celery tasks cover only `noop` and `echo`; no Celery ingestion task is registered.
- Repository test execution needs a sandboxed runner. The Test lab runs static checks and marks discovered tests as not executed. Full SWE-bench issue resolution is therefore not implemented; the current SWE-bench harness measures retrieval only.
- HumanEval and MBPP are not runnable yet because there is no verified code-generation model loop or sandboxed execution. Devign is not runnable yet because the scanner is rule-based, not a trained vulnerability classifier.
- The `main`/`master` snapshots used for SWE-bench retrieval checks are newer than the benchmark base commits, and the evaluation samples are small.
- Search indexes are held in API process memory. One 46k–54k chunk repository takes about 750 MB and 15–22 s to index on first search; the cache holds up to 3 repositories in LRU order. A database-side pgvector search path is needed for much larger deployments.
- Stored embeddings use 1,536-dimensional float vectors; the two heavy repositories grew the local database to about 1.1 GB.
- GitHub cloning needs network access to github.com.
- Some settings pages (model routing and integrations) and the admin page still use preview data.
- Email verification and password-reset tokens are returned for local development; no email delivery provider is connected.
- GitHub webhook handling queues jobs for repositories whose name matches the pushed repository; full incremental sync is not implemented.
