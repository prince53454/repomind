# 16. Deployment Architecture

| Field | Value |
| --- | --- |
| Status | Planned deployment. No Compose file, manifest, image or backup exists. |
| Version | 0.1 |
| Core runtime | Docker Engine with Docker Compose on Linux x86_64 |
| Optional runtime | Kubernetes for the control plane in M7; sandbox runners stay on dedicated Docker hosts |
| Related | [03 System Architecture](03-system-architecture.md), [13 Security](13-execution-security.md), [15 Observability](15-monitoring-and-observability.md) |

## 1. Deployment principles

1. **Open-source core.** A complete deployment uses no paid service or license.
   Local models are the default. Hosted model APIs are optional.
2. **Separate the sandbox boundary.** Any deployment that processes untrusted
   repositories runs sandboxes on dedicated runner hosts, not on the control-
   plane host. Single-host Compose is for development and evaluation only.
3. **Pin everything that affects a run.** Application images, sandbox images,
   model configuration, prompts, policies and database migrations are versioned.
4. **Keep data together in backups.** PostgreSQL and object storage form one
   recovery unit. A database backup without matching artifacts is incomplete.
5. **Start simple, scale by process.** Docker Compose is the reference for v1.
   Add replicas and runner hosts before adding orchestration complexity.

## 2. Reference deployment profiles

| Profile | Use | Hosts and resources | Limits |
| --- | --- | --- | --- |
| A. Development | Local evaluation, tests, contribution | One Linux host: 8 vCPU, 16 GB RAM, 100 GB SSD, no GPU required. Small local model on CPU. | Single host shares control plane and sandbox. Not for untrusted or private-code production use. |
| B. Team reference | Beta, small team, private repositories | Control-plane host: 16 vCPU, 64 GB RAM, 500 GB SSD, optional 24 GB GPU. Runner host: 8 vCPU, 32 GB RAM, 200 GB SSD. | One deployment, up to 100 repositories and 25 concurrent runs by test; runner concurrency default 4. |
| C. Scaled or HA (M7) | Larger teams, higher availability | Three control-plane nodes, PostgreSQL primary plus standby, replicated object storage, separate model nodes, runner pool. | Requires measured capacity planning, backup drills and operational ownership. Not a v1 gate. |

Profile B is the reference for performance targets in
[02 Requirements](02-requirements.md). A GPU is optional for the control plane.
With no GPU, use a CPU-capable local embedding and reasoning model with smaller
context and expect lower throughput and quality.

## 3. Reference topology

```mermaid
flowchart LR
    subgraph CP["Control-plane host (Zone 3)"]
        proxy["Caddy reverse proxy"]
        web["Next.js web"]
        api["FastAPI API"]
        wi["Celery ingest workers"]
        wx["Celery index workers"]
        wa["Celery agent workers"]
        wm["Celery maintenance and beat"]
        gw["Model gateway"]
        mgpu["Local model runtime: vLLM or Ollama"]
    end

    subgraph DATA["Data services (Zone 4, private network)"]
        pg[("PostgreSQL + pgvector")]
        redis[("Redis")]
        obj[("MinIO object storage")]
    end

    subgraph OBS["Observability, internal only"]
        otel["OTel collector"]
        prom["Prometheus"]
        graf["Grafana"]
        loki["Loki"]
        tempo["Tempo"]
    end

    subgraph RH["Dedicated runner host (Zone 6)"]
        runner["Sandbox runner service"]
        sandbox["Ephemeral Docker sandboxes"]
    end

    user["User browser"] -->|"HTTPS 443"| proxy
    proxy -->|"/, /_next"| web
    proxy -->|"/api/v1 and /auth"| api
    api --> pg
    api --> redis
    api --> obj
    redis --> wi
    redis --> wx
    redis --> wa
    redis --> wm
    wi --> pg
    wx --> pg
    wa --> pg
    wi --> obj
    wx --> obj
    wa --> obj
    wa --> gw
    wx --> gw
    gw --> mgpu
    wa -->|"mTLS execution API"| runner
    runner -->|"signed GET and PUT only"| obj
    runner --> sandbox
    api --> otel
    wa --> otel
    runner --> otel
    gw --> otel
    otel --> prom
    otel --> loki
    otel --> tempo
    prom --> graf
    loki --> graf
    tempo --> graf
```

Only the reverse proxy publishes ports to users. Observability UIs stay on an
internal network and are reached through an authenticated operator path or VPN.

## 4. Network segmentation and ports

| Network | Members | Rules |
| --- | --- | --- |
| Edge | Proxy, web | Proxy can reach web and API. Web cannot reach data stores. |
| App | Proxy, web, API, workers, gateway | API can reach workers only through Redis queue, not inbound HTTP. Workers have no inbound service ports. |
| Data | API, workers, maintenance, database, Redis, object storage | Data stores accept connections only from control-plane services. Web has no route. |
| Model | Gateway, local model runtime | Only the gateway can call model runtime endpoints. Workers call only the gateway. |
| Runner control | API and workers to runner | Private address and mTLS. One destination port, default 8443, not exposed on the public interface. |
| Runner egress | Runner to internal object storage and OTel collector | Allowlisted endpoint addresses and ports only. No general internet. |
| Builder | Builder container to package proxy only | Dedicated Docker network; no route to data, model, runner API or general internet. |

Default ports and exposure:

| Service | Internal port | Public |
| --- | --- | --- |
| Reverse proxy | 80, 443 | Yes, 443 serves HTTPS; 80 redirects to HTTPS. |
| Web | 3000 | No, only through proxy. |
| API | 8000 | No, only through proxy. |
| Model gateway | 8100 | No. |
| Model runtime | 8000 or 11434, configured | No. |
| Runner API | 8443 | No, private and mTLS only. |
| PostgreSQL | 5432 | No. |
| Redis | 6379 | No. |
| Object storage API and console | 9000, 9001 | No. Console disabled or operator-only. |
| Observability UIs | 3000, 9090, 3100, 3200 | No public exposure. |

PostgreSQL, Redis, object storage and observability services bind to internal
interfaces. Docker publishes no ports for them on the host's public address.

## 5. Reverse proxy requirements

- TLS terminates at the proxy. Use trusted certificates, for example Let's
  Encrypt for a public hostname or an internal CA for private installs. TLS 1.2
  minimum, TLS 1.3 preferred. HSTS enabled after HTTPS is confirmed.
- Routes: `/api/v1/*`, `/auth/*` and `/api/v1/runs/*/events` go to the API;
  everything else goes to the web app. `/_next/*` static assets can have long
  cache headers.
- Server-sent events: disable response buffering and compression for the event
  route, set a long read timeout, and allow the 15-second heartbeat to keep the
  connection alive. HTTP/2 is supported when the proxy and clients agree.
- Request body limits default to 2 MB for JSON routes. Artifact uploads do not
  pass through the public API; runners use object storage directly. Credential
  bodies are small.
- Security headers: strict Content Security Policy for the web app, frame
  denial, `nosniff`, referrer policy, permissions policy. API responses are JSON
  or attachments with restrictive headers.
- Basic connection and request-rate limits sit at the proxy. Per-user and
  per-organization limits also run in the API with Redis token buckets.
- Operator endpoints for Grafana, Prometheus and the object-storage console are
  not routed by the public proxy.

## 6. Services and Compose profiles

| Compose profile | Services |
| --- | --- |
| `core` | proxy, web, api, worker-ingest, worker-index, worker-agent, worker-maintenance, beat, postgres, redis, minio, model-gateway |
| `models` | Local model runtime: vLLM GPU profile or Ollama CPU profile |
| `observability` | otel-collector, prometheus, grafana, loki, tempo |
| `runner-dev` | Runner service and Docker socket access for development on the same host. Never enabled on a control-plane host that holds real data with untrusted code. |
| `backup` | Scheduled pgBackRest or pg_dump job and object-storage mirror job |

A separate `compose.runner.yaml` runs the sandbox runner on the dedicated runner
host. It includes the runner service, a rootless Docker Engine managed by the
host, and preloaded sandbox images. The control plane connects to it over the
private network with mTLS.

Database and sandbox image preparation:

- Build or pull pinned control-plane images by digest from a trusted registry or
  OCI archive.
- Build sandbox images in CI from the `sandbox-images` contexts. Verify
  signatures or digests, store SBOMs, and preload the Python Pytest image on
  runner hosts. Images are never built from repository content.
- PostgreSQL image includes pgvector, pg_trgm, pgcrypto and citext or the
  deployment runs a managed compatible PostgreSQL. The extensions are created by
  migration, not by container startup scripts with elevated rights.

## 7. Configuration and secrets

### 7.1 Configuration groups

| Group | Examples | Storage |
| --- | --- | --- |
| Deployment identity | Environment name, public base URL, version, log level | Environment or config file |
| Database and Redis | Host, port, database name, TLS mode, connection pool sizes | Config plus secret file references |
| Object storage | Endpoint, bucket names, region, path-style setting | Config plus secret file references |
| Model gateway | Endpoint, timeouts, concurrency, model profile file path, hosted-model deployment switch | Config file; provider keys as secret files |
| Local model runtime | Model names, paths, context size, GPU memory settings | Config file, mounted read-only |
| Runner | Runner URL, internal CA, client certificate, policy bundle, capacity limits | Secret files mounted into control-plane services |
| OIDC | Issuer URL, client ID, redirect URI, client secret file, allowed domains | Config plus secret file |
| Retention and limits | Snapshot, run, artifact and log retention; repository limits; default budgets | Environment defaults, organization overrides in database |
| Feature switches | Hosted models disabled, visual publishing disabled, debug redaction mode off | Config file, validated at startup |

Model profiles live in `configs/models` and are mounted read-only. A profile
declares provider type, endpoint, model identifier, context window, output
limit, capabilities, and optional price table. Profile changes create a new
config version and require a gateway reload or restart. Organization settings
only choose from deployment-approved profiles and caps.

### 7.2 Secret delivery

- Use Docker secrets, file mounts with mode 0400, or an external secret manager
  that projects files. Do not bake secrets into images, Compose files committed
  to Git, command-line arguments or environment variable values that appear in
  process listings.
- Required secrets: database password, Redis password, object-storage keys,
  session signing secret, CSRF secret, credential encryption master key, OIDC
  client secret, optional provider API keys, runner mTLS keys and internal CA.
- The credential master key is backed up separately from the database and
  object-store backups, for example in an offline sealed secret store. A
  database-only restore reveals only ciphertext.
- Master key rotation: decrypt and re-encrypt credentials under a new key
  version in a background job, verify all rows, then retire the old key. The
  key version is stored on each encrypted record.
- Service containers run as non-root, with read-only root filesystems where the
  runtime allows and a writable temp directory. No `no-new-privileges` omission
  for app containers.

## 8. Service sizing starting points

| Component | Replicas at profile B | Starting resource request | Notes |
| --- | --- | --- | --- |
| Proxy | 1 | 0.5 vCPU, 256 MB | Small; scales with connections. |
| Web | 1 | 1 vCPU, 1 GB | Stateless. |
| API | 2 | 2 vCPU, 2 GB each | Holds SSE connections; cap per replica. |
| Agent worker | 2 processes | 2 vCPU, 4 GB per process slot | One run per slot. Memory depends on context handling. |
| Ingest and index workers | 2 each | 2 vCPU, 4 GB each | Index workers call the gateway; parser children have separate caps. |
| Maintenance and beat | 1 | 1 vCPU, 1 GB | Locks prevent duplicate scheduled jobs. |
| Model gateway | 1 to 2 | 2 vCPU, 2 GB each | GPU concurrency is limited here. |
| PostgreSQL | 1 primary | 8 vCPU, 32 GB RAM | Working set must hold HNSW and active data. 64 GB host total. |
| Redis | 1 | 1 vCPU, 2 GB | Queue and cache; persistence enabled for faster recovery, not correctness. |
| Object storage | 1 MinIO node | 2 vCPU, 4 GB | Disk sized for snapshots and artifacts. |
| Observability | 1 each | 4 vCPU, 8 GB total | Sampling and retention control growth. |
| Local model runtime | 1 GPU | 24 GB GPU memory reference, or CPU equivalent | Model size and context determine fit. |
| Runner host | 1 host | 8 vCPU, 32 GB RAM, 200 GB SSD | Four default sandboxes at 2 vCPU and 4 GB each, with headroom for runner and page cache. |

These are starting points, not guarantees. Every beta deployment measures queue
wait, memory, search latency and runner saturation before raising limits.

## 9. Install, bootstrap and upgrade

### 9.1 Install and bootstrap

1. Prepare Linux hosts. Install Docker Engine, enable rootless mode on runner
   hosts, create service users and directories, configure the host firewall and
   time sync.
2. Generate secrets and internal CA material. Store them in secret files with
   restricted ownership. Record the master key in the operator's backup escrow.
3. Pull pinned images and sandbox images. Verify digests and scan results.
4. Run the one-shot migration job. The API does not auto-migrate on startup.
5. Start data services, then API, workers, gateway, web and observability.
6. Create the first owner through the bootstrap command or one-time setup route
   protected by a local-only token. Disable open self-registration in production.
7. Configure model profiles and local model runtime. Run the gateway capability
   probe. Hosted models stay off.
8. Register the runner host with its certificate and verify capacity.
9. Run the smoke check: sign in, create organization and project, index a small
   fixture repository, run search and a sample investigation, then a sample fix
   with a prepared offline cache.
10. Confirm health, dashboards and a first backup.

### 9.2 Upgrade

1. Review release notes and migration compatibility. Take a verified backup.
2. Stop scheduling new work or let the queues drain. Runs pinned to an old graph
   version must resume on a compatible worker. Incompatible runs must finish or
   be explicitly stopped; they are never silently migrated.
3. Run forward migrations. Migrations follow expand-contract and are backward
   compatible with the previous application release for the rollout window.
4. Roll out API and web, then workers, gateway, runner service and sandbox image
   allowlist. Old and new workers may overlap only when graph versions are
   compatible.
5. Resume queues. Verify in-flight runs, a sample new run and a sandbox
   conformance check.
6. Keep the previous application images and policy bundle for rollback. A
   rollback is safe only while the schema remains compatible. Destructive
   migrations wait a full release.

## 10. Backup, restore and disaster recovery

| Data | Backup method | Frequency | Notes |
| --- | --- | --- | --- |
| PostgreSQL | Continuous WAL archiving with base backups using pgBackRest, or scheduled `pg_dump` for small installs | WAL continuous; base daily; dump hourly optional | Encrypt backups. Test restore monthly. |
| Object storage | Bucket replication or versioned mirror using `mc mirror` or equivalent, with checksums | Incremental, at least hourly | Snapshots and artifacts share the recovery point with the database. |
| Configuration and secrets | Encrypted configuration backup; master key separately escrowed | On change | Without the master key stored credentials are unrecoverable. |
| Observability data | Not part of product recovery | Not applicable | Dashboards and alert rules are configuration in Git. |
| Redis | Not backed up as product data | Not applicable | Rebuilt; reconciler re-publishes queued work. |
| Sandbox runner local state | None | Not applicable | Active executions become infrastructure errors and may be retried. |

Recovery order:

1. Restore PostgreSQL to the chosen point in time.
2. Restore the object-storage bucket from the matching backup point.
3. Verify artifact hashes referenced by restored runs and snapshots. A missing
   or mismatched artifact marks the related run or snapshot incomplete. It is
   never treated as a pass.
4. Restore configuration and secrets, including the correct master key version.
5. Start services and let reconciliation recover queued work. Any run that was
   mid-execution at the backup point is resumed from its last checkpoint only
   if its execution and artifact records are consistent. Otherwise it ends
   `failed` with an infrastructure error.
6. Validate with a smoke run and a sandbox conformance test.

Default targets are RPO 24 hours and RTO 4 hours for the simple layout. WAL
archiving and replicated storage improve RPO. The operator sets stricter
targets when needed. A backup is not considered valid until a restore drill
passes.

## 11. Scaling and capacity

| Pressure | First response | Later option |
| --- | --- | --- |
| API latency | Add API replicas, reduce SSE per-replica cap, check database queries and pool size. | Read replica for history and search reads; retrieval service extraction. |
| Ingestion backlog | Add ingest and index workers; raise embedding concurrency; schedule large syncs off peak. | Shard large repository indexing by subtree; dedicated index pool. |
| Agent runs wait | Add worker slots and model capacity; verify budgets and retry storms. | Dedicated queues by organization tier; parallel probes after evaluation. |
| Sandbox wait | Add runner hosts or capacity; preload images. | Runner pool with organization affinity and per-tenant quotas. |
| PostgreSQL CPU or memory | Tune HNSW and queries; prune old snapshots; move observability elsewhere. | Partition large tables, add read replicas, or split vector retrieval to a dedicated store. |
| Object storage | Lifecycle rules and retention; expand disk. | Distributed object store or external S3-compatible service. |
| Model GPU saturation | Lower concurrency, route cheap roles to smaller models, add GPUs. | Separate GPU pools per profile and priority queue. |
| SSE connections | Add API replicas; route SSE with least-connection balancing. | Dedicated event gateway. |

At 5 million chunks, PostgreSQL memory sizing must include the halfvec HNSW
index, full-text GIN indexes and query working memory. Operators should use the
measured index size from M6, not only the raw vector estimate.

## 12. Kubernetes option (M7)

Kubernetes is optional and not required for v1 acceptance.

- Control-plane services run as Deployments. PostgreSQL, Redis and object
  storage are StatefulSets or external compatible services. Observability runs
  as its own stack.
- Namespace separation: `repomind-system`, `repomind-data`, `repomind-obs`,
  `repomind-models`.
- Pod Security Standards restricted for application namespaces. NetworkPolicies
  implement the network table in Section 4. No privileged pods.
- Sandbox runners do not run inside the shared cluster network. They stay on
  dedicated Docker hosts outside the cluster, or on a separately tainted,
  isolated node pool with no cluster credentials and host-level Docker. The
  default recommendation is separate hosts, because a runner holds a Docker
  daemon and shared-kernel sandboxes.
- Model serving uses GPU node pools with taints and device plugins. Only the
  gateway can reach them.
- Backups use the same database and object-storage strategy. Kubernetes
  snapshots alone do not prove backup consistency across the two stores.

## 13. Air-gapped and restricted networks

For restricted environments:

- Mirror control-plane images, sandbox images and model weights into an internal
  registry and object store. Pin digests.
- Allow Git fetch only to internal Git hosts through an egress rule and
  repository allowlist. External public Git is blocked.
- Use an internal package mirror or prebuilt dependency cache for approved
  installs. The builder proxy points only to that mirror.
- Disable hosted models. Run local models.
- Provide an offline bundle for upgrades and backups. Time sync and certificate
  rotation still need a local source.

Air-gapped support is a deployment mode of the same components, not a separate
product. It is tested in M7 after the beta baseline is stable.

## 14. Deployment acceptance checks

1. A clean profile B install reaches healthy state, completes bootstrap and runs
   the smoke fix on the prepared fixture repository.
2. Only the proxy exposes public ports. Scans from web, worker and sandbox
   networks cannot reach databases, Redis, runner API or model runtime directly.
3. Sandbox runner runs on a separate host from the control plane. No control-
   plane container mounts the Docker socket.
4. The public event route streams SSE without proxy buffering and reconnects
   after a forced disconnect.
5. Restoring PostgreSQL and object storage to a matched backup point passes the
   artifact hash checks and a sample run.
6. An upgrade with an in-flight compatible run completes without corrupting the
   run or validation report. An incompatible graph version run is not resumed.
7. A Redis flush during queued work does not lose accepted runs. The reconciler
   republishes and completes them.
8. Killing a runner host marks active executions as infrastructure errors and
   the run ends truthfully or retries within budget.
9. Only HTTPS with the configured certificate serves users. Security headers and
   request size limits are present.
10. Secrets are delivered by file or secret store, and no secret appears in
    Compose configuration committed to version control, command arguments,
    logs or images.
