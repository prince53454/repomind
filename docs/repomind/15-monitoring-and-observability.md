# 15. Monitoring and Observability

| Field | Value |
| --- | --- |
| Status | Planned design. No instrumentation, dashboard or alert exists. |
| Version | 0.1 |
| Stack | OpenTelemetry Collector, Prometheus, Grafana, Loki, Tempo (all open source) |
| Related | [03 System Architecture](03-system-architecture.md), [06 Orchestration](06-multi-agent-orchestration.md), [13 Security](13-execution-security.md), [16 Deployment](16-deployment.md) |

## 1. Goals

1. An operator can see whether the platform is healthy and where work waits.
2. A developer can trace one run from API request through agent steps, model
   calls, sandbox executions and artifact writes.
3. A reviewer can reconstruct what a run did and why an outcome label was set.
4. Alerts find real user impact: failed runs, stuck queues, unsafe sandbox
   behavior, model outages and capacity exhaustion.
5. Observability data never becomes a second leak path for code or secrets.

Observability has four distinct streams. They are often confused:

| Stream | Purpose | Store | Retention default |
| --- | --- | --- | --- |
| Product event timeline (`run_events`) | User-visible, ordered, durable run progress and SSE replay | PostgreSQL | 90 days |
| Audit log (`audit_logs`) | Security and compliance actions by actors | PostgreSQL, append-only | 365 days |
| Metrics | Aggregated health, latency, saturation and counts | Prometheus | 15 days local, longer by operator |
| Traces and logs | Debugging and performance analysis | Tempo and Loki | 7 days traces, 14 days logs |

The product timeline is not replaced by logs. Audit events are not kept only in
Loki. Retention is configurable.

## 2. Instrumentation

### 2.1 OpenTelemetry coverage

| Component | Automatic instrumentation | Manual spans and attributes |
| --- | --- | --- |
| FastAPI API | HTTP server, SQLAlchemy, HTTP clients | Auth context (actor type not ID unless needed), search phases, SSE connection lifetime, artifact stream. |
| Celery workers | Task execution, retries | Snapshot stages, agent nodes, tool calls, graph transitions, lease actions. |
| Model gateway | HTTP server and client calls | Provider call, queue wait, schema validation and repair, fallback routing, token counts. |
| Sandbox runner | HTTP server, Docker API calls | Spec validation, materialize, container start, watch, collect, cleanup. |
| Web (optional client telemetry) | Not required for v1 backend SLOs | No user identifiers or code content. Client errors can be sent to a separate endpoint with opt-in by the operator. |

Propagation uses W3C Trace Context. Celery task headers carry the trace context.
The worker passes trace headers to the model gateway and runner. The runner
creates its own child spans for container lifecycle and sends them to the OTel
collector over its restricted network path.

### 2.2 Span model for a run

```text
run.execute (root span; run_id, mode, project_id)
  ├─ step.triage (node, attempt, model_key, prompt_hash)
  │    └─ model.generate (profile, provider, latency, tokens, validation)
  ├─ retrieval.search (phase, candidates, degraded)
  ├─ step.investigate
  │    ├─ tool.search_code
  │    ├─ tool.get_neighbors
  │    └─ model.generate
  ├─ step.reproduce
  │    ├─ execution.submit (execution_id, purpose, image_digest)
  │    └─ execution.collect (status, duration, failure_class)
  ├─ step.patch
  ├─ step.verify
  │    ├─ execution.submit
  │    └─ policy.evaluate (policy_version, outcome)
  ├─ step.critic
  ├─ step.report
  └─ run.finalize (outcome)
```

Trace attributes are allowlisted. Useful attributes include `run_id`,
`step_id`, `execution_id`, `snapshot_id`, `node`, `agent_role`, `model_key`,
`profile_key`, `policy_version`, `status`, `outcome`, token counts, byte counts,
candidate counts, duration and degradation reason. IDs in trace attributes are
for debugging and are not metric labels.

Do not record in spans or span events:

- Prompt text, model completion text, chain-of-thought, code contents, diffs or
  log excerpts.
- Secrets, tokens, cookies, credentials, signed URLs or user issue text.
- Full error bodies from providers or Git remotes. Record a safe code and a
  redacted, bounded message.

Tail sampling in the collector keeps 100% of traces with errors, policy
violations, security events or slow runs above a threshold. Normal runs are
sampled at a configurable rate. Agents workers always write durable step rows,
so sampling does not lose the product timeline.

## 3. Structured logs

- All services write JSON lines to stdout. The container runtime or collector
  ships them to Loki.
- Standard fields: `timestamp`, `level`, `service`, `version`, `environment`,
  `message`, `request_id`, `trace_id`, `span_id`, `org_id` when applicable,
  `run_id`, `step_id`, `execution_id`, `snapshot_id`, `error_code`.
- Log messages are short event names plus safe context, for example
  `execution_finished` with `status` and `duration_ms`. Avoid free-form dumps of
  objects.
- Log levels: `debug` for development diagnostics that remain redacted,
  `info` for lifecycle events, `warn` for degraded operation and retries,
  `error` for failed operations requiring attention.
- Redaction runs in the logging handler as a final guard, not only at call
  sites. Known key names, token patterns, cookies, authorization headers and
  configured canary markers are replaced with `[redacted]`.
- Logs must not include code, issue text, model prompts or raw test output.
  Detailed redacted output belongs in artifacts with access control.
- Loki labels stay low cardinality: `service`, `level`, `environment`,
  `version`. Do not use `run_id`, `org_id` or `path` as Loki labels; keep them
  in the log body and search with filters.

## 4. Metrics

Metric names use the `repomind_` prefix and Prometheus conventions. Avoid labels
whose value count grows with users, runs, repositories, files or paths.

### 4.1 Core metrics

| Area | Metrics |
| --- | --- |
| API | `repomind_http_requests_total{route,method,status}` and `repomind_http_request_duration_seconds` histograms with route templates. `repomind_auth_failures_total{reason}`, `repomind_rate_limit_rejections_total{route_class}`, `repomind_sse_streams_active`. |
| Database | `repomind_db_pool_connections{state}`, `repomind_db_query_duration_seconds{operation}` for selected operations, slow query count, migration version info. |
| Queues | `repomind_celery_queue_depth{queue}`, `repomind_celery_task_duration_seconds{queue,task,status}`, `repomind_celery_task_retries_total{task}`, worker heartbeat age. |
| Snapshots | `repomind_snapshots_total{status}`, `repomind_ingest_stage_duration_seconds{stage,status}`, files and chunks counted per snapshot, embedding batches, skip counts by reason, bytes. |
| Runs | `repomind_runs_active{status,mode}`, `repomind_run_duration_seconds{mode,outcome}`, `repomind_run_outcomes_total{mode,outcome}`, `repomind_run_budget_exhausted_total{limit}`, `repomind_run_lease_recoveries_total`, `repomind_run_steps_total{node,status}`. |
| Agents | `repomind_agent_rounds`, `repomind_no_progress_stops_total{node}`, `repomind_validation_failures_total{kind}`, `repomind_approvals_pending`, `repomind_approvals_expired_total{kind}`. |
| Models | `repomind_model_requests_total{profile,provider,model,status}`, `repomind_model_request_duration_seconds{profile}`, `repomind_model_queue_seconds{profile}`, token counters by profile and kind, `repomind_model_validation_repairs_total`, `repomind_model_fallbacks_total{from_profile,to_profile}`, `repomind_model_estimated_cost_micros_total` only when prices exist. |
| Retrieval | `repomind_search_requests_total{mode,degraded}`, `repomind_search_duration_seconds{mode}`, `repomind_search_candidates` histogram, `repomind_embedding_requests_total{status}`. |
| Sandbox | `repomind_executions_total{purpose,status}`, `repomind_execution_duration_seconds{purpose}`, `repomind_runner_start_duration_seconds`, `repomind_runner_capacity{state}`, `repomind_execution_policy_rejections_total{reason}`, `repomind_execution_cancellations_total`. |
| Memory | `repomind_memories{status,scope,kind}`, promotions, retirements, deletions, retrieval uses, expiry jobs. |
| Maintenance | `repomind_retention_deleted_total{resource}`, `repomind_reconcile_fixes_total{type}`, orphan cleanup counts, backup job status. |

### 4.2 Label rules

- Never label metrics with `org_id`, `user_id`, `project_id`, `repository_id`,
  `run_id`, `step_id`, `execution_id`, file path, URL, issue title or model
  prompt. These belong in traces, logs or product tables.
- Model names and profiles are bounded values. Provider error codes use a
  normalized safe set.
- Route labels use route templates such as `/api/v1/runs/{run_id}`, not actual
  IDs.
- A label review is part of adding a metric. High-cardinality labels fail
  review.

## 5. Dashboards

Provisioned as code and versioned with the deployment:

| Dashboard | Key panels |
| --- | --- |
| Platform health | Request rate and errors, p95 latency, active SSE streams, database pool, Redis and object-store health, worker heartbeats, runner capacity. |
| Ingestion | Active snapshots by stage, stage latency percentiles, success and failure rate, files and chunks, skip reasons, embedding throughput, incremental reuse ratio. |
| Runs and agents | Active runs by status and mode, queue wait, run duration by outcome, budget exhaustion, lease recoveries, step failures, no-progress stops, approvals pending and expired. |
| Models | Requests and latency by profile, queue wait, token rates, schema validation failures, fallback rate, provider errors, estimated cost when configured, hosted egress status. |
| Sandbox | Executions by purpose and status, start latency, duration, timeout and cancellation rates, runner capacity, policy rejections, infrastructure error rate. |
| Retrieval and memory | Search latency and degraded rate, candidate counts, mode mix, memory active and candidate counts, memory use in runs. |

Grafana alert panels and runbook links are stored with the dashboard. Dashboards
do not display code or issue content.

## 6. Health checks

| Check | Endpoint or mechanism | Behavior |
| --- | --- | --- |
| API liveness | `GET /health/live` | Process is running. No dependency calls. |
| API readiness | `GET /api/v1/health/ready` | Verifies database, Redis, object storage and schema compatibility. Does not require the model gateway for read-only traffic; reports model state separately. |
| Worker health | Redis heartbeat key with expiry plus queue lag | Missing heartbeat removes a worker from routing and triggers an alert. |
| Maintenance worker | Last successful reconciliation timestamp | Stale timestamp alerts; another instance can take the lock. |
| Model gateway | Health and readiness plus per-profile circuit state | Readiness is. Down model profiles are reported separately; runs pause or fail, lexical search continues. |
| Sandbox runner | Private health endpoint and capacity metric | Unready runners receive no work. Existing containers are killed and reported on restart. |
| Repository fetcher | Queue lag and recent failure rate | Fetch failures are visible per stage; no separate liveness endpoint required. |

Readiness failure removes an instance from the reverse proxy rotation. The API
must not report ready if its schema version is outside the supported range.

## 7. Alerts

Alerts are symptom-based where possible. Each alert has an owner, a runbook
link and a documented action.

| Alert | Condition (starting point) | Severity | First response |
| --- | --- | --- | --- |
| API high error rate | 5xx ratio above 2% for 5 minutes | Critical | Check dependency health, recent deploy and database pool. |
| API latency SLO burn | p95 read latency above target for 10 minutes | High | Check database, slow queries and saturation. |
| Search degraded | Hybrid degradation above 5% for 10 minutes | High | Check model gateway, query embedding path and pgvector. |
| Queue backlog | Oldest queued task above 10 minutes or depth growing for 15 minutes | High | Check worker count, task failures and database health. |
| Stale running work | Any run or snapshot has an expired lease with no recovery for 5 minutes | High | Check reconciler and maintenance worker. |
| Worker heartbeat loss | Ready worker count drops below configured minimum for 2 minutes | High | Check worker process and host resources. |
| Runner unavailable | No ready runner for 2 minutes | High | Check runner service, Docker daemon and mTLS certificate. |
| Sandbox infrastructure errors | Execution infrastructure error rate above 3% for 10 minutes | High | Drain affected runner, inspect Docker, storage and signed URLs. |
| Execution timeouts | Timeout rate doubles baseline for 30 minutes | Warning | Check repository patterns, limits and runner load. |
| Model gateway failures | Profile error rate above 5% for 5 minutes | High | Check model runtime, GPU memory and fallback configuration. |
| Hosted egress while disabled | Any request routed to a hosted provider while deployment or org policy is disabled | Critical | Treat as a policy bug or misconfiguration. Block egress and investigate. |
| Policy violation | Any `verified` report with a failed mandatory criterion, or protected-path change accepted | Critical | Stop using the affected policy version, audit recent reports, fix policy code. |
| Approval backlog | Pending approvals above threshold or expired approvals rising | Warning | Notify owners; runs are waiting on people, not infrastructure. |
| Database saturation | Connections above 80% or disk above 80% | High | Reduce pools, investigate growth and prune or expand. |
| Disk or object storage low | Free space below 15% on database, object storage or runner hosts | High | Expand or prune; ingestion and executions may fail. |
| Backup failed | No successful PostgreSQL or object backup in 24 hours | Critical | Fix backup, verify last good restore point. |
| Audit write failure | Audit insert errors above zero | Critical | Stop mutating operations that need audit until resolved. |

Alerts route to the operator's alert manager. The self-hosted reference can use
Grafana Alerting with local receivers. No paid service is required.

## 8. Service level objectives

| SLI | SLO target | Measurement |
| --- | --- | --- |
| API availability | 99.5% single-host, 99.9% HA reference, monthly, excluding planned maintenance | Successful non-5xx responses over eligible requests at the reverse proxy and API. |
| API read latency | 95% of reads below 300 ms on reference profile B | Server-side histogram, excluding SSE lifetime. |
| Search latency | 95% of hybrid searches below 2 seconds | Search span duration. |
| SSE first event | 95% of new runs emit first step event within 2 seconds of step start | Event timestamps correlated with step records. |
| Run infrastructure reliability | 99% of runs do not end `failed` from internal infrastructure causes | Run outcomes with failure category. |
| Ingestion reliability | 98% of valid, in-limit sync requests become ready | Exclude rejected invalid sources and limit failures. |
| Sandbox infrastructure reliability | 99% of executions do not end in infrastructure error | Runner result classes. |
| Verification integrity | 100% of `verified` labels computed by the current policy engine with all criteria recorded | Database policy audit query. |
| Secret and tenancy safety | Zero confirmed leaks in release security tests | Security suite results. |

Error budget policy:

- At 50% monthly budget burn, feature work continues with increased alert
  attention.
- At 75%, reliability fixes get priority over new features for the affected
  component.
- At 100%, the team freezes risky changes for that component until the error
  budget recovers. Security and integrity SLOs are hard gates regardless of
  error budget.

These targets are aspirational until measured in beta. Failed targets get a
recorded remediation plan, not a silent target change.

## 9. Run explainability and audit

The UI timeline is built from `run_events` and `run_steps`. For each terminal
run, a reviewer can see:

- Pinned snapshot, commit, graph version, prompt bundle hash, policy version and
  model routing.
- Every step with role, attempt, timing, model, token counts and validation
  status.
- Hypotheses and their evidence with source snapshot lines or execution IDs.
- Patch attempts, validation failures and the accepted patch.
- Base, patched and regression executions with test outcomes and failure
  classes.
- Verification criteria computed by the policy engine and residual risks.
- Approvals, actors, scope and decisions.
- Artifacts with hashes and retention.

Audit logs record actor and organization events: sign-in success and failure
counts, session revocation, membership and role changes, API key create and
revoke, credential create, rotate and revoke, repository connect, sync and
unlink, run create, cancel, approval decision, memory promotion and deletion,
organization settings change, deletion request and export. Audit metadata
contains IDs and safe values, never secrets or code.

## 10. Data protection in telemetry

- The OTel collector uses attribute allowlists and a redaction processor before
  export. Unknown attributes are dropped for traces and metrics.
- Telemetry has its own retention limits and is not backed up as product data.
- Observability services are on an internal network. Grafana, Prometheus and
  Loki are not exposed publicly by default. If exposed, they require OIDC and
  authorization at the proxy.
- Canary secret tests check logs, traces, metrics attributes and audit metadata.
- The model gateway records token and latency metrics centrally, but prompt and
  completion content only in redacted `run_messages` and artifacts under run
  retention. Observability backends do not hold prompts by default.
- Operators can reduce log volume and trace sampling to control cost without
  losing product timeline or audit records.

## 11. Acceptance checks

1. One run can be traced from the API request through each graph step, model
   call, execution and artifact write using `run_id` and trace ID.
2. A code and secret canary injected into a repository, issue and model output
   never appears in logs, traces, metrics or audit metadata.
3. No metric has an unbounded label such as `run_id`, `org_id`, path or URL.
4. Killing a worker, runner or Redis triggers the expected health signal and
   alert in the test environment.
5. A run with no policy-approved outcome cannot show `verified` in any metric,
   event or dashboard.
6. SSE reconnect and event ordering can be verified from event records alone.
7. Dashboards show active runs, queue wait, model latency, sandbox outcomes and
   ingestion stages from seeded test data.
8. An operator can query the audit log for a specific approval decision and see
   the actor, time, scope, run and outcome.
9. Backup failure and stale maintenance alerts fire in alert tests.
10. Telemetry retention jobs delete traces, logs and metrics markers according
    to policy without touching product timeline or audit data.
