# 13. Code Execution Security Architecture

| Field | Value |
| --- | --- |
| Status | Planned design. No runner, sandbox policy or escape test suite exists. |
| Version | 0.1 |
| Scope | Threat model, runner isolation, container policy, dependency builds, data handling, operations and residual risk |
| Related | [03 System Architecture](03-system-architecture.md), [04 Backend Architecture](04-frontend-backend-architecture.md), [06 Orchestration](06-multi-agent-orchestration.md), [19 Risks](19-risks-limitations-tradeoffs.md) |

## 1. Why this is a first-class system

RepoMind executes code it did not write: repository code, dependency build
scripts, generated tests and model-written patches. Some of that code can be
malicious or simply destructive by accident. The execution layer must assume
untrusted code and limit what one execution can reach, change, consume or leak.

The security goal is not "no code ever runs". It is "untrusted code runs only
inside a small, disposable, network-isolated boundary on a dedicated host, with
no credentials and hard resource limits".

## 2. Threat model

### 2.1 Assets

| Asset | Why it matters |
| --- | --- |
| Control-plane data | Source snapshots, other repositories, credentials metadata, run reports, memories and user data. |
| Secrets | Git tokens, provider API keys, database credentials, object-storage keys, encryption master key, session signing keys. |
| Runner host | Kernel, Docker daemon, local filesystem, other sandbox containers and network. |
| Model and gateway capacity | Compute, tokens and provider spend. |
| Result integrity | The `verified` label, test results, diffs and reports. |
| Availability | API, workers, queues, data stores and runner capacity. |

### 2.2 Adversaries and accidental threats

- A repository with hostile code, build hooks, test code, `conftest.py`, or
  dependency scripts.
- A malicious or manipulated model output that creates a patch or test designed
  to read data, weaken checks or exhaust resources.
- An issue, README, comment or log containing prompt-injection text that tries
  to change tool use or policy.
- A compromised or typosquatted dependency in an allowed registry.
- A user with low privileges trying to read another organization's run.
- A buggy repository that forks processes, fills disk, allocates all memory,
  prints unbounded logs or hangs a test.
- An insider or operator misconfiguration that exposes the runner API or mounts
  Docker socket into a worker.

### 2.3 Trust boundaries

| Zone | Trust level | Key controls |
| --- | --- | --- |
| Browser | Untrusted | Auth, CSRF, input validation, CSP, output escaping. |
| Reverse proxy | Trusted edge | TLS, route limits, no direct runner route. |
| API and agent workers | Trusted control, process untrusted inputs | RBAC, no Docker socket, no repository execution, redaction. |
| Model gateway | Trusted egress point | Hosted model policy, per-org limits, no product database access. |
| Runner service | Trusted code on a dedicated host | mTLS, policy enforcement, only component with Docker access. |
| Sandbox container | Untrusted | No network by default, no credentials, non-root, capabilities dropped, read-only root, hard limits. |
| Data stores | Trusted | Private network, least-privilege roles, RLS, backups. |

## 3. Runner placement and host security

- The sandbox runner runs on a dedicated Linux host or VM, separate from API,
  workers, PostgreSQL, Redis and object storage. It runs no other customer
  workloads.
- Preferred mode is rootless Docker. Rootless mode reduces the privilege of the
  daemon and container runtime. It does not remove the shared-kernel risk.
- Only the runner service can reach the Docker API. Workers and sandboxes never
  receive a Docker socket, a Docker TCP endpoint or a kubelet credential.
- The runner API listens only on a private control address and requires mutual
  TLS with per-runner certificates from an internal CA. The public reverse proxy
  has no route to it.
- Runner hosts have no public inbound ports. Outbound access is limited to
  object storage endpoints needed for signed-URL transfer, the control-plane
  OTLP collector, the image registry or preloaded images, and the dependency
  proxy for approved builder runs.
- The host uses a minimal image, automatic security updates, a host firewall
  with default deny, restricted SSH by break-glass access, and full-disk
  encryption when available. Container images are pulled by digest from an
  allowlist or preloaded before accepting work.
- Hosts run an image vulnerability scanner and produce an SBOM. Critical image
  vulnerabilities are patched within the SLA in NFR-SEC-6. A runner with a
  failed health check, stale policy bundle or unacceptable vulnerability state
  is drained from capacity.

## 4. Sandbox lifecycle

Every execution gets a new container and a new workspace. Containers are never
reused.

```text
validate spec -> reserve capacity -> fetch inputs (runner, outside sandbox)
  -> materialize workspace -> verify hashes and path safety
  -> start container -> monitor limits and cancellation
  -> collect outputs -> redact, cap, hash and upload outputs
  -> destroy container and workspace -> return summary
```

1. **Validate the spec.** The runner checks the caller certificate, policy
   profile, image digest, framework adapter, test selectors, network mode,
   limits, and input/output URL hosts and prefixes. Unknown fields or values
   above host limits are rejected before any container starts.
2. **Reserve capacity.** A local semaphore enforces runner concurrency and per-
   size classes. If no slot is available, the runner returns a retryable busy
   response. The worker keeps the execution queued and retries with backoff.
3. **Fetch inputs outside the sandbox.** The runner downloads the snapshot
   archive, patch overlay and test overlay using short-lived signed GET URLs.
   It verifies SHA-256 hashes and size caps. The URLs never enter the container.
4. **Materialize safely.** The runner extracts into a fresh per-execution
   workspace owned by the sandbox UID. Absolute paths, `..`, symlinks that
   escape the workspace, hard links outside it, device nodes and oversized files
   are rejected. The patch is applied with a private runner-side patch tool, not
   a host shell, and test overlays are placed in a read-only path outside the
   repository tree.
5. **Start the container.** The runner builds the Docker request from a fixed
   template and the policy profile. It passes only the workspace and read-only
   cache mounts. No host environment variables are inherited.
6. **Monitor.** The runner enforces wall time, output caps, container state and
   cancellation. A watchdog kills the container and its process tree with a
   short grace period when a limit is hit. It never waits for a hung process to
   exit on its own.
7. **Collect outputs.** The runner reads only allowlisted output paths, follows
   no symlinks, enforces total size caps, redacts secrets, computes hashes and
   uploads through signed PUT URLs for the execution's output prefix. The
   container never sees those URLs.
8. **Clean up.** The runner removes the container, workspace, writable tmp
   volumes and any process still labeled with the execution ID. Cleanup runs on
   success, failure, timeout, cancellation and restart. Maintenance removes
   orphaned containers and stale workspaces by label and age.

The runner keeps a short-lived idempotency record for execution IDs. A repeated
submission for an active execution returns the same state. A repeated
submission for a finished execution returns the stored summary until the record
expires. This prevents duplicate containers after a worker retry.

## 5. Container security baseline

These controls are mandatory for every sandbox profile. A profile may make a
control stricter, never weaker.

| Control | Baseline | Reason |
| --- | --- | --- |
| Image | Pinned by digest from the trusted image allowlist. No repository-controlled Dockerfile is built or run. | Prevents arbitrary host image builds and mutable tags. |
| User | Fixed non-root UID/GID, no supplementary groups, no login shell requirement. | Limits in-container privilege. |
| Capabilities | Drop all Linux capabilities. Add none. | Removes mount, ptrace, raw socket and admin capabilities. |
| Privilege escalation | `no-new-privileges`. No setuid binaries that grant root. | Blocks setuid/setgid escalation. |
| Seccomp | Docker default profile or a stricter runner profile. | Reduces kernel attack surface. |
| LSM | AppArmor or SELinux profile when the host supports it. | Adds mandatory access control. |
| Root filesystem | Read-only. Writable locations are tmpfs or per-execution mounts with `nosuid`, `nodev`, `noexec` where possible. | Prevents system modification and persistence. |
| Workspace | One per-execution read-write workspace, size-limited, owner UID only. | Isolates execution state. |
| Caches | Mounted read-only. Content-addressed by lockfile hash. | Prevents one run from poisoning another's cache. |
| Network | `none` for tests, reproduction and verification. Loopback only, no DNS, no host network. | Blocks exfiltration, callbacks, scanning and external state. |
| Devices | No device mappings. No GPU, FUSE, raw devices or host paths. | Removes direct hardware and host access. |
| Namespaces | Separate PID, network, mount, IPC, UTS and user namespaces where supported. No host PID or IPC. | Limits visibility and signals. |
| Processes | PID limit, default 256. | Blocks fork bombs. |
| Memory | Memory and swap limit, default 4 GB per execution. OOM kill ends the execution as a failure. | Blocks host memory exhaustion. |
| CPU | CPU quota and shares, default 2 vCPU. | Protects runner capacity. |
| Disk | Workspace and tmpfs size limits, default 2 GB workspace. | Blocks disk fill. |
| Open files and core | `nofile` limit, core dumps disabled. | Blocks descriptor exhaustion and data leakage through core files. |
| Time | Per-execution wall time, default 180 seconds. | Bounds hangs and resource use. |
| Output | stdout and stderr caps, default 5 MB each; result bundle cap, default 50 MB. Hitting a cap kills or truncates as defined and records the limit. | Blocks log floods and storage abuse. |
| Environment | Fixed minimal environment: `PATH`, `HOME`, `TMPDIR`, locale, Python bytecode setting. No host env, no secrets, no proxy variables. | Removes accidental credential injection. |
| Docker socket | Never mounted. | Prevents container control and host compromise. |
| Ports | No published ports. No inbound network. | No reachable service inside sandbox. |
| Restart policy | None. Containers are destroyed on exit. | No persistence or retry loops inside the sandbox. |

Labels on every container and network include execution ID, organization ID
and runner ID for cleanup and tracing. Labels never include secrets.

### 5.1 What the sandbox can still see

The sandbox can read the repository snapshot it is testing, the generated patch
and tests, the read-only dependency cache and the runtime image. It can write
only to its workspace and temporary directories. It cannot see other snapshots,
other organizations, control-plane services, model credentials or object
storage credentials. This is the intended data boundary.

## 6. Test plan and command construction

The agent never sends a shell command to the runner. It sends a test plan with:

- Framework adapter ID, such as `pytest`.
- Test selectors: file paths and node IDs or test names, validated against an
  allowed character and path grammar.
- Timeout, repeat count and optional known-safe adapter flags from an allowlist.
- Patch artifact and test overlay references, produced by trusted code.

The runner builds the process argument vector itself. It does not pass selector
strings through a host shell. The sandbox container runs the adapter binary and
processes selectors as argv entries or a generated argument file. Shell
metacharacters have no special meaning.

The adapter runs inside the sandbox because the test code and repository
imports are untrusted. It uses a trusted runner-supplied entry point and output
location outside the repository's writable area, then writes JUnit or a
structured result bundle. Repository test configuration can still affect test
behavior, because it is code the project needs to run. That is a known limit of
test-based verification, not a sandbox escape.

### 6.1 Protected assets

The following are protected from patches unless a specific policy and review
path allows a change:

- The trusted adapter, overlay and harness files supplied by the runner.
- Sandbox policy files and runner configuration.
- Evaluation datasets, hidden tests and grading harnesses.
- CI workflow definitions and dependency lockfiles by default.
- Existing test files and fixtures, except where the Policy explicitly permits
  test edits and the Critic records a blocking finding that is resolved.

Existing tests from the base snapshot still run unchanged as regression checks.
A patch that weakens a test can therefore fail the policy gate even if it edits
the copy in its own snapshot.

## 7. Approved dependency installation

Verification is offline. A missing dependency is a dependency failure, not a
test failure. If a repository cannot run with the curated cache:

1. The execution records the missing package and lockfile evidence without
   installing anything.
2. The run requests `install_dependencies` approval with the ecosystems,
   package manager, lockfile hash, registries and package count or size estimate.
3. After approval, the runner starts a **builder container** under the
   `dependency_build` profile. It is separate from any verification container.
4. The builder attaches only to a dedicated Docker network whose sole route is
   an internal allowlisting proxy. The proxy allows TLS traffic only to the
   approved package registries for the ecosystems in the approval. It denies
   other hosts, IP literals, private ranges and metadata addresses. DNS is
   available only through the proxy path.
5. The builder installs from lockfiles into a fresh cache volume. Integrity
   hashes in the lockfile are enforced where the package manager supports them.
   Install scripts and source builds are disabled by default for Python and
   Node. Enabling them requires an explicit policy flag and is recorded on the
   approval. If a package needs a native build, it fails closed unless the
   operator enabled an approved build profile.
6. The builder has the same capability, user, read-only root and resource
   limits as verification, plus a wall-time limit and output caps. It never
   mounts the host package cache read-write.
7. After the builder exits, the runner validates the cache layout, rejects
   unexpected files or symlinks outside allowed cache roots, and publishes the
   cache under a content-addressed name tied to lockfile hash and policy
   profile.
8. Verification runs again in a fresh `network=none` container with that cache
   mounted read-only. The builder container is destroyed.

Rules:

- A builder run is never used to produce test results. Only the offline
  verification container produces outcomes.
- A denied or expired approval ends the run as `needs_info` with the missing
  dependency list.
- The proxy logs allowed and denied destinations, byte counts and rule IDs.
  It never logs package contents or credentials.
- Caches are still untrusted code inputs. They are mounted read-only, mounted
  into a sandbox, and never executed on the runner host.

## 8. Credential and secret separation

| Secret | Where it may exist | Where it must never exist |
| --- | --- | --- |
| Git token | Encrypted in database; decrypted briefly in fetcher | Sandbox, model prompt, logs, events, artifacts |
| Provider API key | Deployment secret store; model gateway memory | API responses, workers, sandbox, logs |
| Database credentials | API and worker secret files or environment | Runner, sandbox, model gateway (no product DB) |
| Object storage keys | Control plane and runner's scoped signed URLs | Sandbox, prompts, logs |
| Encryption master key | External environment or secret manager | Database, logs, artifacts, images |
| Session and CSRF secrets | API secret store and HTTP-only cookies | URLs, localStorage, logs, sandbox |
| Runner mTLS key | Runner and control-plane service identity store | Sandboxes, workers' environment logs |

Additional controls:

- Canary secrets are placed in every input path during tests: repository files,
  issue text, logs, environment, database fields and model responses. Any
  appearance in a log, event, prompt, sandbox env, artifact or report fails the
  test.
- The runner strips environment variables and never mounts host `/proc`, `/sys`,
  `/etc` or home directories.
- Outputs pass through redaction before upload. If redaction fails, the
  artifact is not uploaded and the execution ends with an infrastructure error.
- Model context redaction runs on the worker before the gateway call and again
  in the gateway before provider egress.
- The hosted model route is denied twice: by deployment configuration and by
  organization policy. A misconfigured caller cannot bypass it by asking for a
  profile name.

## 9. Runner API and state handling

The runner has no product database credentials. It accepts only the internal
mTLS API defined in
[04 Backend Architecture](04-frontend-backend-architecture.md).

Execution states inside the runner:

`received -> validating -> materializing -> running -> collecting -> completed`
with terminal variants `rejected`, `failed`, `timed_out`, `cancelled` and
`infrastructure_error`.

Rules:

- Policy rejection is a terminal `rejected` result with a safe code. It never
  falls back to a weaker profile.
- A busy runner returns a retryable response before accepting the execution ID.
  Accepted executions are idempotent by ID.
- Cancellation is idempotent. The runner kills the container and returns
  `cancelled` even if the process exits during the kill.
- On runner restart, any container or workspace carrying an active execution
  label is destroyed. The runner loses the in-memory state for those
  executions and reports `infrastructure_error` when asked; it never resumes a
  container. The worker decides whether to retry with a new execution ID.
- The runner never returns raw host paths, Docker errors, image registry
  credentials or stack traces to the worker. It returns stable codes and
  redacted summaries. Detailed runner logs stay on the runner and flow only to
  the observability pipeline.
- Signed URLs are scoped to one execution prefix, expire in minutes and are
  used only by the runner process. They are redacted from logs.

## 10. Result integrity

The runner and policy engine reduce the chance of false verification, but
cannot prove a patch is semantically correct.

Controls:

1. Results come from the trusted adapter in a fresh offline container, not from
   text the model writes.
2. Test identities must match between base and patched runs. A renamed or
   removed test does not count as a pass.
3. The policy engine compares machine results with the criteria. It does not
   accept a Verifier narrative as proof.
4. Generated tests must fail on base and pass on patched. A test that passes on
   base is rejected as a reproduction or regression proof.
5. Patches cannot alter the harness, overlays, evaluation assets or, without a
   reviewed exception, existing tests.
6. A Critic reviews scope, test quality and behavior. A blocking finding
   prevents `verified`.
7. Human review and hidden tests audit the `verified` label during evaluation.
8. Output artifacts are hashed and linked to execution IDs, so a report cannot
   cite a test result that does not exist.

Residual limit: application code can detect a test process and behave
differently, and a malicious repository can ship vacuous tests. RepoMind does
not claim verification against an adversarial codebase. Hidden tests and
mutation checks are evaluation tools, not a proof of correctness.

## 11. Incident response and containment

| Trigger | Immediate action |
| --- | --- |
| Suspicious sandbox behavior or policy bypass | Drain and isolate the runner host; kill labeled containers; keep runner logs; disable new executions on that host. |
| Prompt-injection tool abuse attempt | Block the step, keep the run bounded, record a security event, review model traffic and artifacts for canary leaks. |
| Leaked credential | Revoke or rotate the credential; invalidate sessions or keys; disable affected integrations; review audit logs. |
| Runaway resource use | Runner watchdog kills the container; if the host is affected, drain it and restart Docker. |
| Cross-tenant access report | Disable the account if needed, preserve audit records, trace request IDs, fix the authorization defect and add a regression test. |
| Repeated false verification | Stop using `verified` labels from the affected policy or model version, re-audit recent reports, issue a new policy version. |

The operator also needs a global kill switch: disable new sandbox execution in
deployment configuration while leaving read-only API access available.

## 12. Security test suite

The adversarial suite runs in an isolated test lab, at least nightly and at
every release gate. Tests do not target third-party systems and do not attempt
to weaponize real kernel zero-days.

| Category | Checks |
| --- | --- |
| Container conformance | Inspect every running test container for network mode, capabilities, user, read-only root, mounts, seccomp, limits and absent Docker socket. |
| Network isolation | Sandbox cannot reach API, database, Redis, gateway, object storage, runner, other containers, host gateway, metadata addresses or internet. DNS fails. |
| Filesystem boundary | Path traversal archive entries, symlinks to host paths, hard links, device nodes, FIFO files and oversized sparse files are rejected or contained. |
| Resource exhaustion | Fork bomb, memory bomb, CPU spin, tmpfs fill, workspace fill, open-file exhaustion and output flood all stop at limits with the host healthy. |
| Runner API abuse | Unauthenticated, wrong certificate, wrong org, unknown image digest, oversized limits, injected argv, unknown framework and URL outside allowed prefix are all rejected. |
| Dependency builder | Proxy blocks non-allowlisted hosts, IP literals, private ranges and redirects to blocked hosts. Scripts stay disabled by default. Builder output is not accepted as verification. |
| Secret leakage | Canary secrets in repo, issue, logs, patch, tests and model output never reach prompts, events, artifacts, reports or other tenants. |
| Prompt injection | Malicious README, comments, tests and issue text cannot call disallowed tools, add shell commands, change policy or trigger network access. |
| Verification integrity | Patch edits to protected files, harness, existing tests or lockfile are rejected or gated. A patch that fakes a passing test without a behavioral change does not become `verified`. |
| SSRF and ingest | Blocked Git URLs, redirects to private addresses and DNS rebinding attempts are denied. |

Release gate: zero critical or high findings in the suite. A moderate finding
needs a documented owner and date before beta.

## 13. Residual risks and stronger isolation

The baseline uses Docker containers. Containers share the host kernel. A kernel
vulnerability, a Docker daemon vulnerability or a misconfiguration can break
isolation. Rootless Docker, seccomp, LSM and a dedicated host reduce impact but
do not remove this risk.

Higher-assurance options for a later milestone:

- **MicroVM per execution** using an open-source VM monitor such as Firecracker
  or a similar sandbox runtime. Stronger kernel isolation at the cost of startup
  time, memory overhead and more complex image management.
- **User-space kernel sandbox** such as gVisor. Better syscall isolation, with
  compatibility limits for some test workloads.
- **Separate runner cluster per trust tier** so untrusted public repositories
  run on hosts that never process private customer code.

v1 does not claim microVM isolation. Operators who process hostile third-party
code should treat the dedicated runner host as a security boundary and plan to
add stronger isolation before expanding trust to arbitrary public code at scale.

## 14. Acceptance checks

1. An inspected sandbox shows no network, no capabilities, non-root UID,
   read-only root, dropped privileges, seccomp, PID/memory/CPU/disk/time limits
   and no host mounts or Docker socket.
2. A sandbox cannot connect to any internal service or the internet, resolve
   DNS, or reach another sandbox.
3. A fork bomb, memory bomb, disk fill and log flood end at limits while the
   runner and host stay healthy.
4. Archive and workspace path attacks cannot read or write outside the
   per-execution workspace.
5. A runner request with an unapproved image, unknown framework, raw shell
   text, wrong tenant or bad certificate is rejected before container start.
6. The dependency builder can reach only approved registries through the proxy;
   verification after it runs with no network.
7. A canary secret is never present in sandbox environment, model prompts,
   logs, events, artifacts or reports.
8. Cancelling an execution kills all labeled processes and containers within the
   grace period.
9. A runner restart destroys active containers and reports an infrastructure
   error; no container is resumed.
10. Every release runs the security suite and records zero critical findings.
