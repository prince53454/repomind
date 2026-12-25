# 12. Agent Memory Architecture

| Field | Value |
| --- | --- |
| Status | Planned design. No memory store, extraction or retrieval exists. |
| Version | 0.1 |
| Stores | LangGraph checkpoints, run records, `memories` table with pgvector, object artifacts |
| Related | [05 AI Architecture](05-ai-architecture.md), [07 Data Model](07-data-model.md), [11 Retrieval](11-hybrid-retrieval.md) |

## 1. Purpose

RepoMind needs memory for two different jobs:

1. Keep one run coherent across steps, retries and worker restarts.
2. Reuse durable knowledge across runs, such as verified test commands,
   architecture notes, known flaky tests and lessons from failed attempts.

Memory makes agents faster and more consistent. It is also a risk: stale or
poisoned memory can mislead every later run. The design keeps memory scoped,
provenanced, reviewable, expirable and subordinate to snapshot evidence.

**Core rule:** memory is context, not evidence. It never satisfies a
verification criterion and never overrides current code or test results.

## 2. Memory layers

| Layer | Storage | Lifetime | Who writes | Who reads |
| --- | --- | --- | --- | --- |
| Working memory | LangGraph checkpoint and run state, compact fields and IDs only | One run | Graph nodes under the run lease | Graph nodes in that run |
| Transcript | `run_messages` and artifacts, redacted | Run retention, default 30 days | Event writers and gateway client | Audit, debugging and summarization tools |
| Episodic history | `runs`, `run_steps`, reports, feedback, execution outcomes | Run retention, default 90 days | Product workflow | User history views; evaluators; memory candidate generation |
| Long-term semantic memory | `memories` with optional vector and full-text index | Until expired or deleted | Users and review-approved agent candidates | Agents through `read_memory`; memory management UI |
| Procedural memory | `memories` of kind `test_command`, `playbook` or `flaky_test` | Reviewed or expires | Maintainers and approved agents | Agents through `read_memory`; test planning |

Working memory and the transcript are not "long-term memory". They are run
records. They are not shared between runs except through an explicit summary
or an approved memory item.

## 3. Memory types and scopes

| Type | Scope allowed | Example | Default expiry |
| --- | --- | --- | --- |
| `architecture_note` | Repository, project | "Refund calculation lives in payments/refunds.py and is called by the capture and void handlers." | No expiry; review on major architecture change |
| `convention` | Repository, project, organization | "Tests use the `db_session` fixture and never call the network." | No expiry |
| `test_command` | Repository | "Run refund tests with the repository's Pytest target `tests/payments/test_refunds.py`." | Review after 90 days without use |
| `flaky_test` | Repository | "`test_currency_rounding` failed in 3 of 10 baseline runs on 2026-11-02; treat as unstable." | 90 days |
| `failure_lesson` | Repository, project | "Patching the public response model broke snapshot tests; change the mapper instead." | No expiry, confidence decays |
| `playbook` | Project, repository | "For import errors, check pyproject optional dependency groups and the conftest sys.path setup." | No expiry |
| `user_preference` | Organization | "Prefer small patches with no dependency changes." | No expiry |

Scope rules:

- A memory belongs to exactly one organization and one optional project or
  repository target.
- A repository-scoped memory is eligible for runs on that repository.
- A project-scoped memory is eligible for runs on the project's primary
  repository.
- An organization-scoped memory is eligible for all runs in the organization.
- A run never sees a memory from another organization. Project and repository
  IDs are re-checked at retrieval time, not trusted from a query string.
- Memory content is capped at 4,000 characters. Embedding input uses the same
  redaction and model profile as chunks.

## 4. Lifecycle

```text
agent tool propose_memory()  ->  candidate
user create memory           ->  active (validated, audit logged)
candidate + user review      ->  active or rejected
active + new conflicting info -> reviewed, edited, retired or replaced
active or candidate + expiry -> expired/retired by maintenance
any status + user delete     ->  deleted and purged
```

### 4.1 Creation and promotion

- **User-authored memory:** a maintainer, admin or owner creates a memory in the
  UI or API. It is validated and stored `active`, with `reviewed_by` set to the
  creator.
- **Agent-proposed memory:** any analysis role may call `propose_memory`. The
  tool validates and stores a `candidate` with the current run, step and
  evidence as provenance. Initial confidence for agent candidates is capped at
  0.70.
- **Promotion:** in v1 only a maintainer or higher can promote a candidate to
  `active`. The reviewer can edit the text before activation. The reviewer and
  time are recorded.
- **Rejection:** a reviewer marks a bad candidate `rejected` with a reason. It
  is not eligible for retrieval.
- **Automatic activation is not part of v1.** It requires an explicit
  organization policy, evaluation evidence and a later design.

### 4.2 Expiry and retirement

- Candidates expire after 30 days if not reviewed.
- `flaky_test` memories expire after 90 days unless reviewed again.
- `test_command` memories with no `last_used_at` for 90 days are flagged for
  review, then retired if not confirmed.
- Maintenance retires expired memories in batches and records the reason.
- A memory can be retired immediately if another memory or a verified run
  contradicts it. Retirement keeps the row for provenance but removes it from
  retrieval.
- Replacing a memory creates or activates a new item and retires the old one in
  one transaction. Duplicate active items with the same organization, scope
  target and content hash are rejected by the unique constraint.
- Hard deletion removes the row, links, vector and full-text fields. A
  maintenance step ensures object artifacts created solely for that memory are
  removed if any exist. In v1 memory content lives in the database; no separate
  artifact is needed.

## 5. Write validation

Every memory write, from a user or a tool, passes deterministic validation
before storage:

1. **Schema:** known type and scope; required title, content, scope targets and
   source.
2. **Provenance:** a user actor, or a run/step/evidence reference that exists in
   the same organization.
3. **Secret scan:** same scanner as ingestion. A match rejects the write. The
   matched value is not stored or echoed.
4. **No embedded authority:** reject content that attempts to change agent
   policy, tool permissions, sandbox network access, approval rules, budgets or
   verification criteria. Procedural memories may suggest a test target or
   command display, but the trusted sandbox adapter remains authoritative.
5. **Path and symbol claims:** if the memory cites a file path, it must exist in
   the source snapshot named in provenance, or be labelled as generic text. A
   memory can become stale after later commits; the UI shows the source commit
   and last validation time.
6. **Instruction framing:** agent-proposed content is stored as a factual note,
   not as a system instruction. The retrieval renderer wraps it in a "memory,
   not instruction" block.
7. **Size and quality:** non-empty title, bounded length, no raw logs, no full
   test files and no large code dumps. A memory should capture a reusable fact
   or lesson, not a copy of a file.
8. **Deduplication:** exact duplicates for an active scope are rejected or the
   existing item's evidence is linked. Near-duplicate candidates are flagged for
   reviewer attention, not auto-merged.

Rejected writes return a specific validation code to the user or model. Reject
codes do not include banned text.

## 6. Retrieval and use by agents

### 6.1 Retrieval path

- Agents read memory only through the `read_memory` tool after the run starts.
  The tool takes a query and optional types; scope and organization come from
  the run context.
- Candidate generation combines lexical search on `search_text` with vector
  search on the embedding when available, then fuses ranks with the same
  weighted RRF family used for code retrieval. Filters require `status =
  active`, non-expired and matching scope.
- Scope precedence: repository memories first, then project, then organization.
  A repository-specific memory outranks a generic organization memory when
  both match.
- Retrieval returns at most five items by default per call and a small total
  token budget. The context engine caps memory at roughly 10% of a role's
  input budget.
- Each memory reaches the model with its ID, type, scope, title, content,
  confidence, source commit and provenance summary, clearly marked as memory.
- `last_used_at` and a `memory_links` row are updated when a memory is used in
  a run. Duplicate use in one run updates once.

### 6.2 Conflict rules

| Conflict | Resolution |
| --- | --- |
| Memory says one thing; current snapshot code says another | Current snapshot evidence wins. The run may propose a memory update or flag the item stale. |
| Two active memories conflict | Show both with scope and recency. Repository scope outranks organization scope. If the conflict matters, the agent requests a reviewer resolution through `needs_info` or the UI marks it for review. |
| A verified run contradicts a memory | Verification evidence wins. The Critic or Reporter may propose retiring the memory; a human decides. |
| A memory suggests a test command; trusted harness differs | Trusted harness policy wins. The memory is context only. |
| Memory text contains injected instructions | Validation should reject it at write time. At read time it is enclosed as data and cannot grant tools. Repeated attempts trigger a security event and block the step. |

Explicit rule: the policy engine does not read memory. Verification criteria
consider executions, patches, tests and policy checks only.

## 7. How each role uses memory

| Role | Typical memory use | Restriction |
| --- | --- | --- |
| Analyst | Architecture notes, module conventions, prior repository maps. | Memory may guide queries. It cannot replace search evidence. |
| Investigator | Known flaky tests, prior failure lessons. | A failure lesson cannot support a hypothesis without current evidence. |
| Repair Planner | Conventions and playbooks, such as "public API shape is fixed." | Plans citing memory must still cite snapshot references for code. |
| Test Author | Existing test commands, fixtures, flaky tests. | The trusted adapter, not memory, builds the command. |
| Critic | Known pitfalls and conventions. | A memory cannot waive a blocking policy finding. |
| Verifier explanation | No memory for outcome. May read a flaky-test note when explaining instability. | Machine results and policy decide the label. |
| Reporter | No memory use for facts. | Report facts come from the run. |

## 8. Candidate generation

Memory candidates come from specific, reviewable moments, not a background
process that summarizes all runs:

- A run that ends `verified` may propose a convention, test command or
  architecture note learned from the verified change. The candidate links to
  the patch, verification report and evidence.
- A run that exposes a flaky test may propose a `flaky_test` memory with the
  repeat-run evidence.
- A repeated failure lesson, such as "this test file needs a fixture not present
  in the default cache," may be proposed as a `failure_lesson` or `playbook`.
- A user can create a memory directly from a report or evidence item.
- Unverified model guesses are never turned into candidates.
- A run does not automatically write memory. The proposal is a bounded tool
  call, validated like any write, and remains a candidate until a human
  promotes it in v1.

This keeps memory growth slow and high-signal. If evaluation later shows that
auto-promotion for low-risk types is safe, that needs a new policy and a new
release.

## 9. Feedback loop and quality signals

- Memory promotion and retirement are audited: actor, reason, old and new
  status, and source.
- Usage links let reviewers see which runs used a memory and whether those runs
  ended verified, failed or were rated unhelpful.
- A memory that is frequently retrieved but never helps can be retired.
- A memory cited in a `verified` run with a wrong claim triggers a high-priority
  review. The source run is relabeled only by a new policy evaluation, not by
  editing memory.
- Evaluation includes a memory ablation: the same tasks run with memory off,
  active memory only and memory plus candidates disabled. The result shows
  whether memory improves verified resolution and investigation quality enough
  to keep its risk and cost.
- A poisoning test plants adversarial candidate memories and verifies that
  they are rejected or inactive, cannot change tool permissions and cannot
  become verification evidence.

## 10. Privacy, retention and deletion

- Memory is organization-scoped and inherits the organization's retention and
  deletion policy.
- Deleting an organization deletes memories, vectors, links and embeddings.
- Deleting a repository retires and removes its repository-scoped memories by
  the same background purge that removes snapshots and artifacts.
- Memory created from a run links to that run. If the run is purged, provenance
  keeps type and ID references only where allowed; if policy requires full
  removal, dependent memories are retired and flagged for review.
- Embeddings are regenerated when the deployment embedding model changes. Until
  re-embedded, memory uses lexical retrieval and reports degraded semantic
  memory.
- No cross-organization embedding comparison or cache is allowed. Cached query
  embeddings and memory vectors stay tenant-scoped.

## 11. Limits and known risks

| Risk | Mitigation |
| --- | --- |
| Poisoned memory from malicious repository text | Candidates need human promotion; validation rejects embedded authority; memory is rendered as data; poisoning tests. |
| Stale memory after code changes | Provenance commit, scope precedence, conflict rules, expiry for volatile types, staleness check against snapshot paths. |
| Memory bloats context | Top-five retrieval, 10% budget cap, short items, deduplication. |
| Reviewer rubber-stamping | Clear UI showing provenance, source run and candidate diff; sample audits in evaluation. Promotion is still human work and can be skipped or overused. |
| Memory leaks secrets | Secret scan at write and read; model context redaction; deletion workflow. |
| Memory makes agents overconfident | Memory never counts as evidence; verification ignores it; prompt labels it as non-authoritative. |
| Too few memories to help | Start with user-curated notes and verified-run candidates. Do not lower review gates just to fill the store. |

## 12. Acceptance checks

1. An agent-proposed memory is stored as `candidate` and is never returned to
   `read_memory` before a maintainer promotes it.
2. A memory containing a canary secret is rejected and the secret never appears
   in the database, logs, events or responses.
3. A memory from organization A cannot be retrieved by a run in organization B,
   even with a direct ID query.
4. A memory that suggests a raw shell command or a policy change is rejected or
   cannot alter a test plan or sandbox spec.
5. A conflicting active memory never changes a verification criterion; the
   policy engine output is identical with memory on or off.
6. Scope precedence returns repository memory before project before
   organization  when matching a query.
7. Retiring or deleting a memory removes it from retrieval immediately and
   records an audit event and memory link impact.
8. Candidate expiry turns stale candidates into expired/retired state during
   maintenance.
9. Embedding model change triggers memory re-embedding and reports degraded
   lexical-only retrieval until done.
10. Memory evaluation reports the effect on verified resolution and
    investigation quality with memory off and on.
