# Known Limitations

- Evaluation adapters are illustrative; no real SWE-bench run.
- Vector search uses in-memory fallback when pgvector unavailable.
- Sandbox isolation not fully enforced for all code execution paths.
- No real LLM API keys in test environment; tests use fakes.
- Frontend has basic pages only; advanced workflows UI not built.
- Load tests not yet automated.
- Coverage reporting is best-effort.
PY
## Upgrade status (current)

Completed in this upgrade:
- Typed event bus with SSE, replay, heartbeat, reconnect, and duplicate-event deduplication.
- Narration engine and panel.
- Command centre dashboard with real backend workflows.
- Voice input/output with browser-native APIs and secret filtering.
- Architecture explorer with parsed graph data.
- Investigation room with evidence and hypotheses.
- Mission control with lifecycle, approvals, audit logs, and enforcement.
- Proactive notifications with history, read state, filters, preferences, and optional speech.
- Code inspection workspace with Monaco editor, tabs, file explorer, search, go-to-line, diff viewer, diagnostics, and AI actions.

Remaining incomplete:
- Event persistence and cross-process delivery are still in-memory only.
- Real frontend authentication and authorization beyond current test-user flow.
- Sandboxed execution for arbitrary tests is not fully isolated.
- Live LLM credentials are not configured in the test environment.
- Notification read state is organization-shared rather than per-user.
- Code inspection AI actions use agent runs and may be limited by available LLM credentials.
- Large-repository performance depends on backend pagination and graph truncation limits.
- Full end-to-end browser automation tests are not included.
