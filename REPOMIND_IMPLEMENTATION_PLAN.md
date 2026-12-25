# RepoMind Implementation Plan

## Phase 0: Audit and Baseline (Done)

- Audit document created.
- Existing checks pass: 174 backend tests, 11 web tests, build.

## Phase 1: Real Auth Enforcement (Non-Destructive)

- Replace preview session gating with real auth in route guard.
- Redirect unauthenticated users to login.
- Keep preview mode behind a flag for demos.

## Phase 2: Real-Time Event Bus

- Add Redis pub/sub channels per job.
- Add SSE endpoint `/api/v1/stream/activity`.
- Emit events from ingestion worker and scan/test/agent runs.
- Frontend subscribes and updates ActivityFeed live.

## Phase 3: Conversational Command Centre

- Add LangGraph workflow for investigate → retrieve → patch → verify.
- Add `/api/v1/chat` SSE endpoint.
- Add ChatPanel component with streaming and citations.

## Phase 4: Voice Interaction (Optional)

- Add browser SpeechRecognition input.
- Add TTS output (browser or backend).
- Gate behind user opt-in.

## Phase 5: Scale and Performance

- Move search index to DB-side pgvector.
- Reduce first-search latency.
- Add caching metrics.

## Phase 6: Sandboxed Test Execution

- Add isolated runner for repository tests.
- Report real pass/fail instead of not_executed.
- Keep static checks as fallback.

## Phase 7: Real LLM Verification

- Verify OpenAI/Anthropic/Gemini/Ollama with live keys.
- Add provider health checks.
- Never expose keys.

## Phase 8: Visual Polish

- Add live status bar and command suggestions.
- Refine dark theme glow and motion.
- Keep accessibility.

## Phase 9: Documentation and Release

- Update BUILD_STATUS.md with new capabilities.
- Add user guide.
- Tag release.

## Non-Destructive Rules

- Do not remove working features.
- Do not replace real data with mocks.
- Add new capabilities behind flags.
- Run minimal checks after each phase.
