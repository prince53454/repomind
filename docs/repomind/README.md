# RepoMind Engineering Specification

| Field | Value |
| --- | --- |
| Product | RepoMind |
| Document set | Engineering specification |
| Version | 0.1 |
| Date | 2026-12-24 |
| Status | Design only. Nothing is implemented. |
| Audience | Product, engineering, security, platform and QA teams |

This document set defines what RepoMind must do, how its parts fit together,
and how each part will be accepted. It does not contain product code. Shapes
marked as examples describe contracts, not working features.

## 1. Reading order

| Path | Document | Main question |
| --- | --- | --- |
| [01](01-product-requirements.md) | Product requirements | Why build RepoMind and for whom? |
| [02](02-requirements.md) | Requirements | What must the product do, and how well? |
| [03](03-system-architecture.md) | System architecture | How do the major parts work together? |
| [04](04-frontend-backend-architecture.md) | Frontend and backend architecture | How are the UI and services structured? |
| [05](05-ai-architecture.md) | AI architecture | How do models reason over code safely? |
| [06](06-multi-agent-orchestration.md) | Multi-agent orchestration | Which agents act, in what order, with what limits? |
| [07](07-data-model.md) | Data model | What is stored, and how does it relate? |
| [08](08-api-specification.md) | API specification | What contracts do clients and services use? |
| [09](09-repository-ingestion.md) | Repository ingestion | How does source code become an indexed snapshot? |
| [10](10-parsing-and-dependency-analysis.md) | Parsing and dependency analysis | How are symbols and dependencies extracted? |
| [11](11-hybrid-retrieval.md) | Hybrid retrieval | How does RepoMind find the right code? |
| [12](12-agent-memory.md) | Agent memory | What do agents remember, and for how long? |
| [13](13-execution-security.md) | Execution security | How is untrusted code run without harming the host? |
| [14](14-testing-and-evaluation.md) | Testing and evaluation | How do we prove the platform and the fixes are correct? |
| [15](15-monitoring-and-observability.md) | Monitoring and observability | How do we see what happened in a run? |
| [16](16-deployment.md) | Deployment | How is RepoMind installed and scaled? |
| [17](17-folder-structure.md) | Folder structure | Where does each part live in the repository? |
| [18](18-milestones-and-acceptance.md) | Milestones and acceptance | In what order do we build it, and when is it done? |
| [19](19-risks-limitations-tradeoffs.md) | Risks, limits and trade-offs | What can go wrong, and what do we accept? |

Suggested reading paths:

- **Product and delivery:** 01, 02, 18, 19.
- **Core engineering:** 03, 04, 07, 08, 09, 10, 11.
- **AI engineering:** 05, 06, 11, 12, 14.
- **Security and operations:** 13, 15, 16, 19.

## 2. Product at a glance

RepoMind turns a bug report into a verified repair proposal:

1. A user connects a Git repository and selects a branch or commit.
2. RepoMind captures an immutable snapshot and builds a code index.
3. The index holds files, symbols, dependency edges and code chunks. It uses
   PostgreSQL full-text search, pgvector embeddings and graph links.
4. A user starts a run with a problem statement. The run pins one snapshot.
5. Bounded agents triage the report, gather evidence, form hypotheses, plan a
   repair, write a patch and write tests.
6. A separate sandbox runner executes tests in a locked-down Docker container.
7. A deterministic policy engine decides the result label. It grants the
   `verified` label only when reproduction, patch and regression tests pass.
8. The user reviews the report, evidence, diff and test results. RepoMind does
   not push to a remote by default.

## 3. Canonical design decisions

These decisions are binding for this version of the specification. Each one
has a cost. The trade-offs are recorded in [19](19-risks-limitations-tradeoffs.md).

| ID | Decision | Reason |
| --- | --- | --- |
| D-01 | Self-hosted, multi-organization deployment. The default stack needs no paid service. | Teams keep source code and run data in their own environment. |
| D-02 | Local open-weight models are the default. Hosted models are optional and off by default. | Code privacy and no mandatory API cost. Local models need hardware. |
| D-03 | PostgreSQL is the source of truth for product data. Redis is a broker and cache, not a record store. | Status survives a Redis loss. One database is easier to back up. |
| D-04 | Start with a modular monolith for the control plane. Split services only at natural boundaries: model gateway and sandbox runner. | Fewer moving parts while the domain is still changing. |
| D-05 | Celery runs infrastructure and agent jobs. LangGraph checkpoints agent workflow state in PostgreSQL. | Reliable queues plus resumable agent graphs. |
| D-06 | Repository snapshots are immutable and every run pins one snapshot. | Results stay reproducible after the branch moves. |
| D-07 | Parsing uses Tree-sitter syntax trees plus resolved imports and heuristic call edges. | Fast, multi-language parsing without a full compiler front end. Edges carry confidence. |
| D-08 | Retrieval combines PostgreSQL full-text search, pgvector similarity and graph expansion, then fuses ranks. | One database covers three signals. Code identifiers need lexical matching as much as semantics. |
| D-09 | The `verified` label comes from a deterministic policy engine, not from model opinion. | A model must not be able to declare its own patch correct. |
| D-10 | All repository and model-generated code runs on dedicated runner hosts in restricted Docker containers with no network by default. | Treat repositories, patches, tests and build scripts as untrusted. |
| D-11 | Patches never change the trusted test harness. Existing test edits are detected and gated. | Prevents a patch from passing by weakening its own checks. |
| D-12 | v1 executes Python tests with Pytest. TypeScript and JavaScript get indexing and retrieval in v1; their execution adapters come later. | Keeps the first verification path narrow and testable. |
| D-13 | RepoMind never pushes to a Git remote or opens a pull request without a future explicit opt-in. v1 returns a patch and report. | Limits blast radius and avoids write credentials. |
| D-14 | The browser reaches web and API through one origin, routed by a reverse proxy. | Cookies, CSRF protection and server-sent events work without cross-origin complexity. |

## 4. Scope boundaries

**In scope for v1:**

- Git repository ingestion over HTTPS, immutable snapshots and incremental refresh.
- Python, TypeScript and JavaScript code intelligence with Tree-sitter.
- Hybrid code search and dependency exploration.
- Investigation runs that return hypotheses, evidence and a root-cause report.
- Fix runs for Python repositories with Pytest execution and verification.
- Isolated Docker execution, bounded agent loops, approvals for risky steps.
- Organizations, role-based access, audit logs, usage records and run history.
- Self-hosted deployment with Docker Compose. An optional Kubernetes layout is
  specified but is not required for v1 acceptance.

**Out of scope for v1:**

- Auto-merge, auto-deploy, production incident response and live service debugging.
- Multi-repository build and cross-repository patches.
- General chat, code generation from scratch and model training.
- Hosted SaaS billing and compliance certifications.
- Stronger isolation than shared-kernel containers. MicroVM isolation is a
  future option, not a v1 claim.
- Guaranteed bug resolution. RepoMind reports failure and uncertainty as
  first-class outcomes.

## 5. Requirement language

- **Must** means required for the stated milestone.
- **Should** means expected, unless a documented reason defers it.
- **Could** means optional and may be cut without breaking acceptance.
- Requirement IDs are stable: `FR-<AREA>-<n>` for functional requirements and
  `NFR-<AREA>-<n>` for non-functional requirements.
- "Run" means one investigation or fix attempt. "Step" means one node of the
  agent workflow. "Snapshot" means one immutable indexed state of a repository.
- Labels such as `verified` describe the result of checks on one snapshot. They
  are not a guarantee that no defect remains.

## 6. Glossary

| Term | Meaning |
| --- | --- |
| Agent | A bounded software role that uses models and tools inside the run graph. |
| Artifact | A stored file such as a diff, log, test report or snapshot archive. |
| Chunk | A code-aware text unit used for retrieval, with location metadata. |
| Dependency edge | A typed, confidence-scored link between files, symbols or external packages. |
| Evidence | A cited code location, test result or log passage that supports a claim. |
| Graph | The LangGraph workflow that controls a run. |
| Hybrid retrieval | Search that fuses lexical, vector and graph signals. |
| Patch | A unified diff against one pinned snapshot. |
| Run | One user request for investigation or repair, tracked from queue to outcome. |
| Sandbox | A restricted container that runs untrusted repository code. |
| Snapshot | An immutable commit capture with its code index. |
| Verification report | The recorded checks and the deterministic outcome label for one patch. |
