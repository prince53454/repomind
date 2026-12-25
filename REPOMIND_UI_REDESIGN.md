# RepoMind UI Redesign

## 1. Design Direction

JARVIS-style: dark, high-contrast, calm, with a live activity stream and a
conversational command panel. Reuse existing design tokens and components.

## 2. Layout

- Three-column command centre on large screens:
  - Left: navigation (existing sidebar).
  - Center: main content (existing pages).
  - Right: live activity feed + chat panel (new).
- On small screens: collapsible panels.

## 3. Live Activity Feed

- Reuse the existing `ActivityFeed` component.
- Show step-by-step progress with running/done/error states.
- Stream updates via SSE instead of polling.

## 4. Conversational Panel

- Chat input at the bottom of the right panel.
- Streaming responses with citations.
- Voice input button (optional).

## 5. Visualizations

- Ingestion progress bar with file counts.
- Search result cards with score and snippet.
- Security finding severity badges (existing).
- Test lab pass/fail/not-executed counts (existing).
- Analytics metric cards (existing).

## 6. Motion and Feedback

- Keep existing animations (fade, scale, slide, shimmer).
- Add pulse indicator for live streaming.
- Respect prefers-reduced-motion.

## 7. Accessibility

- Keep focus-visible outlines.
- ARIA labels on new controls.
- Keyboard shortcuts for command palette (existing).

## 8. Reused Components

- Button, Card, Badge, Input, Select, Table, Tabs, EmptyState, MetricCard, StatusBadge.
- ActivityFeed.
- HealthStatus.

## 9. New Components

- ChatPanel (streaming).
- VoiceControls (optional).
- LiveStatusBar (connection state).
- CommandSuggestions (quick actions).

## 10. Non-Destructive Rule

All new UI is additive. Existing pages remain usable without the new panels.
