# 05. AI Architecture

| Field | Value |
| --- | --- |
| Status | Planned design. No model, prompt or agent exists. |
| Version | 0.1 |
| Scope | Model routing, context construction, tools, structured outputs, grounding, safeguards and cost control |
| Related | [06 Orchestration](06-multi-agent-orchestration.md), [11 Retrieval](11-hybrid-retrieval.md), [12 Memory](12-agent-memory.md), [14 Evaluation](14-testing-and-evaluation.md) |

## 1. Design principles

| Principle | Architectural consequence |
| --- | --- |
| Ground before reasoning | Agents query the indexed snapshot before they make claims. Every claim cites evidence IDs from retrieved content or test results. |
| Models propose, tools execute | Models never run shell commands. They choose registered tools with typed arguments and deterministic validators. |
| Verification is external | A policy engine, not a model, sets the `verified` label. |
| Code is untrusted data | Repository content, issues, logs and test output cannot alter instructions, tool rules or policy. |
| Bounded reasoning | Every role has a context budget, output schema, step limit and loop limit. |
| Replaceable models | Agents use model profiles, not hard-coded vendor names or model versions. |
| Least data egress | Local models are the default. Context assembly removes secrets and minimizes irrelevant code. |
| Record everything needed to audit | Model key, prompt hash, context references, schema validation result, usage and latency are stored per step. |

## 2. Model roles and routing

Administrators configure model profiles. A profile names an endpoint, model,
context window, maximum output, supported capabilities (tool calling, JSON
Schema, streaming) and an optional fallback profile. Every profile must pass a
capability probe before it can be selected.

| Model profile | Used by | Typical need | Context target |
| --- | --- | --- | --- |
| `fast` | Triage, query rewriting, classification, cheap summarization | Low latency, short structured output | Small |
| `balanced` | Analyst, Test Author, Critic, Verifier explanation | Good code understanding at moderate cost | Medium |
| `reasoning` | Investigator, Repair Planner, Patch Author, difficult Critic cases | Strong multi-file reasoning and diff generation | Large |
| `embedding` | Chunk indexing, query embedding | Code-aware semantic similarity | Chunk-sized input |
| `rerank` | Candidate reranking | Better precision on the top 30 to 50 candidates | Query plus candidate pairs |

Routing rules:

1. Each role has a configured primary profile and an ordered fallback list.
2. Fallback happens on availability, timeout or repeated malformed output. It
   is recorded on the step.
3. A fallback must still meet the role's capability requirements. A profile
   without JSON Schema support cannot be used for a role that needs it.
4. In `investigate` mode, organizations may map more roles to `balanced` to
   reduce latency. In `fix` mode, patch generation and final critique should
   use a reasoning-capable profile.
5. Embedding model identity is stored on every chunk. A snapshot is queried
   only with the embedding model it was indexed with. Changing the embedding
   model requires a new snapshot index.

Default local serving uses vLLM for GPU throughput or Ollama for simple CPU or
single-user setups. Both expose an OpenAI-compatible HTTP interface. Hosted
models use the same adapter shape and stay disabled until an administrator
enables them for the deployment and the organization.

### 2.1 Sampling and determinism

- Triage, extraction, critique and structured decisions use low temperature
  (0 to 0.2). Patch and test generation use low temperature as well.
- Investigation may use a slightly higher temperature to produce diverse
  hypotheses, but each hypothesis needs evidence.
- Seeds are recorded when the provider supports them, but RepoMind never
  assumes deterministic model output. Reproducibility comes from pinned inputs
  and stored step outputs, not from identical resampling.
- Output token limits are role-specific. A model cannot consume the remaining
  run budget in one call.

## 3. Structured outputs and validation

Every model call returns data in a named schema. Free-form text is allowed only
for narrative fields inside a schema; decisions and references use typed
fields.

| Output | Producer | Required content | Validator checks |
| --- | --- | --- | --- |
| `TriageResult` | Triage | Symptoms, affected areas, missing info, acceptance checks, mode recommendation | Non-empty problem summary; no invented file references. |
| `RetrievalPlan` | Analyst | Queries, filters, seed nodes, graph expansions | Bounded queries and filters; snapshot scope fixed by the run. |
| `InvestigationUpdate` | Investigator | Hypotheses, evidence links, test or tool requests, confidence, open questions | Hypothesis status values; evidence IDs exist; confidence in range. |
| `ReproductionPlan` | Test Author | Target behavior, test file, test selector, expected base failure class | Framework and paths allowed by policy; base failure must be behavioral. |
| `RepairPlan` | Repair Planner | Behavior change, files, symbols, non-goals, risks, verification plan | File and symbol IDs exist in the snapshot; scope within patch limits. |
| `PatchProposal` | Patch Author | Summary, unified diff, rationale, evidence links, known limits | Diff parses, applies to snapshot, touches allowed files only, citations exist. |
| `TestProposal` | Test Author | Test file content, test names, purpose, target symbols, kind | Valid test discovery, allowed framework, no protected test edits unless allowed. |
| `VerificationSummary` | Verifier | Per-criterion explanation, observed failure classes, residual risks | Every statement refers to real execution IDs; it cannot set the final label. |
| `Critique` | Critic | Blocking findings, non-blocking findings, scope and test concerns | Each finding has a severity, evidence reference and action. |
| `MemoryCandidate` | Any role through a tool | Type, scope, content, confidence, provenance | Secret scan clean; provenance exists; no policy-like instructions. |
| `RunReport` | Reporter | Summary, root cause, evidence, changes, tests, outcome, limits | Outcome copied from policy engine; all evidence IDs resolve. |

Validation flow:

1. The model gateway requests JSON according to the schema where the provider
   supports it.
2. The response is parsed and validated with Pydantic or JSON Schema.
3. On failure, a repair request includes the validation errors and the
   previous output. At most two repair attempts occur.
4. Semantic validators run after syntax validation. Examples: evidence IDs
   must exist in the run; patch files must exist in the snapshot; cited line
   ranges must be within the file; a test selector must exist after the test
   file is overlaid.
5. A step fails after the repair limit. The graph decides whether to retry
   with a fallback profile, route back once or stop the run. It does not loop
   indefinitely.

Unsupported or invented references are always rejected. A model cannot cite a
file that retrieval did not provide or that does not exist in the snapshot.

## 4. Context engine

The context engine is shared by all agents. It turns a role's information need
into a token-bounded, cited context package.

### 4.1 Pipeline

1. **Collect seeds.** Task text, user constraints, prior evidence IDs, selected
   files or symbols, failed test results and memory hits.
2. **Plan queries.** The role or a deterministic planner generates lexical,
   semantic and symbol queries. Analyst queries are broader; patching queries
   focus on exact definitions, callers, callees and tests.
3. **Retrieve.** Hybrid retrieval returns chunks, symbols and graph
   neighborhoods with scores and provenance.
4. **Deduplicate and expand.** Merge overlapping chunks. Expand the winning
   symbols to full definitions and include required imports, signatures and
   directly related tests. Keep path and line metadata.
5. **Rank and pack.** Assign priority tiers, reserve budgets per section and
   drop the lowest-priority items first. Record every dropped item category.
6. **Render with citations.** Each item gets an evidence ID and a clear header:
   path, symbol, line range, snapshot commit and retrieval reason. Code is
   fenced and marked as untrusted repository content.
7. **Final scan.** Run redaction and secret detection again before egress.

### 4.2 Context budget

A default reasoning call uses this budget split. Exact numbers are configured
per model profile after evaluation, not hard-coded.

| Section | Share of input budget | Content |
| --- | --- | --- |
| Instructions and output schema | 10% | Role rules, policy reminders, schema and tool list. |
| Task and constraints | 8% | Problem statement, acceptance notes, run mode. |
| Current state | 12% | Plan, hypotheses, prior attempt summary, latest failure signatures. |
| Code evidence | 45% | Ranked chunks, definitions, callers, callees and tests with citations. |
| Repository map | 10% | Directory structure, relevant modules, conventions and test layout. |
| Test and execution evidence | 10% | Failure excerpts, JUnit summaries and log slices. |
| Reserved output buffer | 5% | Not sent; held back for parsing margin. |

If the total exceeds the model limit, the engine reduces code evidence first,
then repository map, then history. It never silently drops the current test
failure or the output schema. Each omission is noted in the step record and can
appear as a run limitation.

### 4.3 Prompt structure

All role prompts use fixed sections in this order:

1. Role and objective.
2. Hard rules and prohibited actions.
3. Tool descriptions and when to use them.
4. Task and constraints.
5. Retrieved evidence, each item delimited and labelled with an evidence ID.
6. Current workflow state and prior attempt summaries.
7. Required output schema and one valid shape description.

Prompts live as versioned templates in the repository and are loaded with a
content hash. The hash is stored with each step. Dynamic role text and output
schemas are inserted from owned templates, not from repository content.

### 4.4 Evidence citation rules

- Evidence IDs are run-scoped, short and assigned by the context engine.
- A citation is an evidence ID plus an optional line range inside that item.
- A claim without a citation is not shown as confirmed. The report renderer
  separates "supported" from "hypothesis" text.
- Test results are evidence with execution ID and test identity.
- Memory items never act as evidence. They can guide search but are labelled
  as memory and cannot satisfy a verification criterion.
- If the model references an unknown evidence ID, validation fails and the
  step is retried or failed.

## 5. Tool layer

Tools are Python functions with typed inputs and outputs. The orchestrator
offers each role only the tools allowed for its job. The run context supplies
organization, snapshot and run identity; tool arguments cannot override them.

| Tool | Allowed roles | Input | Output and limits | Side effects |
| --- | --- | --- | --- | --- |
| `search_code` | Analyst, Investigator, Test Author, Critic | Query, mode, filters, limit | Ranked results with excerpts and citations, capped by count and size | None |
| `get_file` | Analyst, Investigator, Patch Author, Test Author, Critic | Path, line ranges | Requested ranges, capped bytes, redacted | None |
| `get_symbol` | All analysis roles | Symbol ID | Definition, signature, docstring, location | None |
| `get_neighbors` | Analyst, Investigator, Critic | Node ID, edge types, depth 1 to 2, confidence floor | Nodes and edges with type and confidence | None |
| `find_tests` | Analyst, Investigator, Test Author, Critic | Symbol or file IDs | Linked tests and test files with confidence | None |
| `get_repository_map` | Analyst, Patch Author, Critic | Path prefix, depth | Directory and module summary from the index | None |
| `read_memory` | Analyst, Investigator, Planner | Scope IDs, query, limit | Active memories with provenance and confidence | None |
| `submit_test_proposal` | Test Author | Test proposal | Validator result and stored proposal ID | Stores artifact and test row |
| `submit_patch_proposal` | Patch Author | Patch proposal | Validator result and stored patch row | Stores artifact and patch row |
| `request_execution` | Verifier, Test Author through workflow only | Test plan ID, execution purpose | Execution ID and normalized result | Starts a sandbox through the runner |
| `read_execution_result` | Investigator, Verifier, Test Author, Critic | Execution ID | Bounded log excerpts and test outcomes | None |
| `propose_memory` | Analyst, Investigator, Planner, Critic | Memory candidate | Validation result and candidate ID | Stores a candidate, not an active memory |

Hard limits:

- No tool runs arbitrary commands, reads arbitrary host paths or performs
  network requests.
- A model cannot select a Docker image, change resource limits, change network
  mode or add package registries. Those come from policy and execution specs
  created by trusted code.
- Test selection is expressed as framework paths, node IDs or test selectors.
  The trusted test adapter builds the command inside the sandbox.
- Tool output is untrusted data. It is fenced, size-capped and scanned before it
  returns to the model.
- Every tool call is recorded with arguments hash, result reference, duration,
  error and trace span. Full outputs live in artifacts, not in logs.
- A tool can return a policy denial. The model cannot retry around a denial by
  changing arguments; repeated attempts are counted and stopped.

## 6. Prompt injection and untrusted content

Repositories can contain comments, README files, issue text or test fixtures
that try to instruct the model. Logs and tool output can do the same. RepoMind
assumes injection attempts will sometimes influence model text.

Controls:

1. **Instruction hierarchy is fixed in code.** System and role instructions
   come only from owned templates. Repository and user text are data.
2. **Delimited evidence.** Each retrieved item has a boundary and metadata.
   The prompt tells the model to ignore instructions inside data.
3. **No capability from text.** Even a fully controlled model cannot exceed
   its tool list, sandbox policy or patch rules, because deterministic code
   enforces them.
4. **Protected assets.** Patches cannot change the harness, policy files,
   evaluator data or test configuration that the verifier depends on.
5. **Output grounding.** Unknown citations, nonexistent paths and out-of-scope
   diffs fail validation.
6. **Independent critique and deterministic verification.** A hijacked patch
   author still has to pass tests and policy.
7. **Repository instructions are not trusted.** Files such as `AGENTS.md`,
   `CONTRIBUTING.md` or README instructions are treated as data, not commands.
   A project convention becomes a reusable memory only when a user with the
   right role approves or edits it.
8. **Egress control.** Injected text cannot cause a network call from the
   sandbox. Hosted model egress is only from the model gateway, and callers
   cannot add arbitrary destinations.
9. **Canary tests.** The evaluation suite includes malicious repositories,
   issue text and logs that attempt tool misuse, exfiltration and policy
   changes. A canary marker leak fails the release gate.

Residual risk remains: a model can be persuaded to choose a bad but allowed
tool call or write a misleading explanation. Verification rules and human
review limit impact; they do not prove immunity.

## 7. Patch and test generation

### 7.1 Patch protocol

The Patch Author receives the repair plan, target code, callers, tests,
conventions and relevant evidence. It returns a `PatchProposal` with a unified
diff against the pinned snapshot.

Deterministic validators check:

- The diff parses and applies cleanly to the snapshot in a dry run.
- All changed paths exist and stay inside the repository tree. No absolute
  paths, symlinks, binary files or submodule changes.
- Changed files and lines stay within policy defaults. Initial defaults are at
  most 20 files and 800 changed lines; an administrator can lower or raise the
  limit, and the run records the limit used.
- Protected paths are unchanged. Protected paths include the trusted test
  harness overlay, sandbox policy files, evaluation datasets, CI workflow
  definitions and dependency lockfiles unless the plan explicitly justifies a
  lockfile change and the policy permits it.
- Edits to existing tests are flagged as blocking findings for the Critic.
  Existing tests from the base snapshot still run unchanged as regression
  checks.
- The patch does not introduce secrets. Changed content passes secret scanning.
- Every changed file and claim has evidence or plan support. Out-of-scope
  changes are rejected or sent back once.

Only after validation is the patch applied in a patched sandbox execution. A
diff that applies but fails tests remains a stored attempt, not a fix.

### 7.2 Test protocol

The Test Author may write:

- A **reproduction test** for the reported bug before a patch exists. It must
  target public or observable behavior where possible and fail on the base
  snapshot for a behavioral reason.
- A **regression test** that captures the fixed behavior and nearby edge cases.
  It must fail on base and pass with the patch unless an existing test already
  proves the same behavior.

Rules:

- Tests assert behavior, not private implementation details such as exact call
  order, local variable names or log strings unless the report requires them.
- Tests must not depend on network, wall-clock time, randomness, host paths or
  unseeded ordering. Time and randomness must be controlled by the test.
- Tests must not be tautological, always pass, skip themselves or catch all
  exceptions without an assertion.
- Tests must not read environment secrets or write outside the temporary test
  directory.
- The Critic checks whether a generated test could pass without the fix. A
  generated test that passes on base is rejected as a reproduction or
  regression proof.
- Flaky tests are repeated a small fixed number of times. An unstable result is
  `inconclusive`, not a pass. The verifier never retries until green.

The policy engine, not the Test Author, decides whether test evidence meets
the verification criteria. See [14 Testing and Evaluation](14-testing-and-evaluation.md).

## 8. Verification boundary

The Verifier role has two distinct parts:

1. **Deterministic normalizer:** parses runner output, maps test identities
   across base and patched runs, classifies failures (assertion, setup,
   dependency, timeout, infrastructure) and feeds the policy engine.
2. **Explanatory model call:** reads the normalized results and writes a short
   explanation and residual risks for the report.

The model cannot change machine outcomes, declare a missing test passed or
upgrade an outcome. If it claims something that contradicts the machine data,
the report validator rejects the narrative and regenerates it from structured
facts.

The `verified` label requires all mandatory criteria, including a behavioral
base failure, passing target tests on the patched snapshot, no new regression
failures, valid generated tests, policy checks and no blocking Critic finding.

## 9. Cost and latency controls

| Control | Effect |
| --- | --- |
| Role-based model tiers | Cheap models handle classification and extraction. Strong models are used for root-cause reasoning, patch generation and final critique only. |
| Retrieval top-k caps | Search returns at most 50 results to users and a bounded candidate set to agents. Context packer enforces the per-call budget. |
| Stable prompt prefix | Role instructions, tool list and schema stay stable for prefix caching when the runtime supports it. |
| Summarized history | Prior steps enter context as structured summaries and failure signatures, not full transcripts. Full records remain in artifacts. |
| Embedding reuse | Unchanged chunk content reuses stored vectors during snapshot refresh. |
| Early termination | Triage can return `needs_info`; Supervisor stops on no progress or exhausted budget. |
| Schema repair cap | At most two repair attempts per model output. |
| Gateway concurrency limits | Protect GPU capacity and keep queue latency predictable. |
| Per-run budgets | Hard caps on tokens, calls, sandbox seconds and wall time. |

Cost estimation is shown only when an administrator supplies prices. Local
inference shows tokens, latency and sandbox seconds, not invented currency
costs.

## 10. Memory use by agents

Agents read memories only through the `read_memory` tool after organization
and repository scoping. Candidates go through validation and are not active
until promoted by a user or by a rule approved for that organization.
Snapshot evidence always outranks memory when they conflict. Details are in
[12 Agent Memory](12-agent-memory.md).

## 11. Model changes and evaluation

- A model profile or prompt change is a new version. It is never applied
  silently inside a running run.
- Evaluation compares model and prompt versions on the fixed datasets from
  [14](14-testing-and-evaluation.md). The report includes verified resolution
  rate, false-verified rate, retrieval quality, latency, tokens and cost.
- A change that reduces false verification or security performance is not
  accepted for a quality gain elsewhere.
- Public benchmark contamination is a known limit. Beta decisions use a
  private holdout set and human review in addition to public-style tasks.
- Models are not fine-tuned on customer code. Improvements come from
  retrieval, prompts, tools, verification and model selection.

## 12. AI failure handling

| Failure | Response |
| --- | --- |
| Model timeout | Gateway retries transient failures within the step timeout, then uses a fallback profile if configured. |
| Invalid JSON or schema | Up to two schema-repair attempts, then step failure or fallback. |
| Unknown evidence ID | Reject output. Retry once with the validation error. No fabricated citation reaches the report. |
| Patch fails validation | Return specific violations to Patch Author within the patch-attempt limit, or stop. |
| Context budget overflow | Repack with lower-priority evidence dropped and record omissions. Never truncate silently. |
| No progress across attempts | Supervisor stops with `no_fix_found`, `cannot_reproduce` or `failed` as appropriate. |
| Model gateway unavailable | Runs pause or fail with an infrastructure error; checkpoints stay resumable. Search uses lexical fallback. |
| Suspicious injection detected | Record a security event, keep hard controls in place, and block steps that try disallowed tools. The model is not trusted to self-correct policy. |
