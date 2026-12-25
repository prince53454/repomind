# RepoMind New Architecture

## 1. Goal

Turn RepoMind into a real-time AI software engineering command centre.
It keeps all existing working features and adds transparent agent operations,
conversational intelligence, live visualizations, and optional voice interaction.

## 2. Layers

### 2.1 Presentation Layer (Frontend)

- Next.js App Router (existing).
- Real-time activity stream via Server-Sent Events (SSE) or WebSocket.
- Conversational command panel (chat with the agent, streaming responses).
- Live visualization widgets: ingestion progress, search results, graph, security findings.
- Voice input/output (optional, browser Speech API + TTS).
- Design tokens reused from existing globals.css.

### 2.2 API Layer (Backend)

- FastAPI (existing) with new endpoints:
  - `/api/v1/stream/activity` (SSE) for live events.
  - `/api/v1/chat` (SSE) for conversational agent.
  - `/api/v1/voice/transcribe` and `/api/v1/voice/speak` (optional).
- Existing REST endpoints reused unchanged.

### 2.3 Orchestration Layer

- LangGraph (new) for multi-step agent workflows:
  - Investigate → retrieve evidence → propose patch → verify → report.
- Reuse existing retrieval, graph, and security modules as tools.
- Human-in-the-loop approval gates (existing patch approve/reject).

### 2.4 Data Layer

- PostgreSQL + pgvector (existing).
- Move search index from in-memory to DB-side pgvector for scale.
- Redis for pub/sub of real-time events.

### 2.5 Ingestion Layer

- Existing background worker (DB-backed, SKIP LOCKED).
- Add event emission to Redis pub/sub for live progress.

### 2.6 Intelligence Layer

- LLM gateway (existing) with verified providers.
- Embeddings: keep hash embeddings for offline; add real embedding providers.
- Retrieval: hybrid (BM25 + dense + sparse) reused.

## 3. Real-Time Event Flow

1. User triggers action (ingest, scan, agent run).
2. Backend publishes events to Redis channel per job.
3. Frontend subscribes via SSE and updates ActivityFeed live.
4. Final result persisted to DB and shown in UI.

## 4. Conversational Command Centre

- A chat panel accepts natural language.
- Agent uses tools: search, graph, security, test lab, analytics.
- Responses stream token by token.
- Citations link to files and lines.

## 5. Voice Interaction (Optional)

- Browser SpeechRecognition for input.
- Backend TTS or browser SpeechSynthesis for output.
- Disabled by default; user opts in.

## 6. Security and Privacy

- No secrets in frontend.
- Real auth enforced.
- Voice data stays local unless user opts in.

## 7. Reused Components

- All existing API contracts.
- Ingestion worker, graph builder, retrieval, security scanner, test lab.
- Frontend component library and design tokens.
- ActivityFeed for live narration.

## 8. New Components

- Event bus (Redis pub/sub + SSE).
- Chat panel and streaming renderer.
- Voice controls.
- Live dashboard widgets.
