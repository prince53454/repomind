export type PreviewRunStatus = "In progress" | "Completed" | "Needs review" | "Failed";

export interface PreviewStage {
  label: string;
  status: "done" | "active" | "pending" | "failed";
}

export interface PreviewDebuggingRun {
  id: string;
  title: string;
  repoId: string;
  repoName: string;
  status: PreviewRunStatus;
  confidence: "High" | "Medium" | "Low";
  startedAt: string;
  duration: string;
  trigger: string;
  summary: string;
  stages: PreviewStage[];
  evidence: { file: string; note: string }[];
}

export const PREVIEW_DEBUGGING_RUNS: PreviewDebuggingRun[] = [
  {
    id: "dbg-4821",
    title: "Checkout total mismatch on retry",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    status: "Completed",
    confidence: "High",
    startedAt: "18 minutes ago",
    duration: "4m 12s",
    trigger: "Issue report",
    summary:
      "Preview analysis points to a duplicated optimistic update in the payment retry path. Two effects can apply the same cart delta after a failed request.",
    stages: [
      { label: "Reproduce", status: "done" },
      { label: "Locate", status: "done" },
      { label: "Hypothesize", status: "done" },
      { label: "Report", status: "done" },
    ],
    evidence: [
      {
        file: "src/components/payment-form.tsx",
        note: "Retry handler calls submit twice when pending resets.",
      },
      {
        file: "src/hooks/use-cart.ts",
        note: "Total is derived from lines after each optimistic update.",
      },
    ],
  },
  {
    id: "dbg-4818",
    title: "Webhook signature failures during replay",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    status: "Needs review",
    confidence: "Medium",
    startedAt: "1 hour ago",
    duration: "6m 03s",
    trigger: "Scheduled check",
    summary:
      "Preview analysis shows two webhook handlers building the signing payload in a different order. Replay fails when both paths share a timestamp window.",
    stages: [
      { label: "Reproduce", status: "done" },
      { label: "Locate", status: "done" },
      { label: "Hypothesize", status: "active" },
      { label: "Report", status: "pending" },
    ],
    evidence: [
      {
        file: "app/api/webhooks.py",
        note: "Payload serialization differs between create and replay.",
      },
      {
        file: "app/domain/ledger.py",
        note: "Idempotency lookup runs before signature validation.",
      },
    ],
  },
  {
    id: "dbg-4815",
    title: "Cart badge stale after quantity update",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    status: "Completed",
    confidence: "High",
    startedAt: "3 hours ago",
    duration: "3m 48s",
    trigger: "Issue report",
    summary:
      "Preview analysis found the header badge reading a cached line count instead of the derived cart total.",
    stages: [
      { label: "Reproduce", status: "done" },
      { label: "Locate", status: "done" },
      { label: "Hypothesize", status: "done" },
      { label: "Report", status: "done" },
    ],
    evidence: [
      {
        file: "src/hooks/use-cart.ts",
        note: "Badge count is not derived from the updated lines array.",
      },
    ],
  },
  {
    id: "dbg-4812",
    title: "Design token contrast regression",
    repoId: "design-system",
    repoName: "acme/design-system",
    status: "Failed",
    confidence: "Low",
    startedAt: "Yesterday",
    duration: "2m 21s",
    trigger: "Pull request",
    summary:
      "The preview run stopped at reproduction because the snapshot did not include the documentation site. No root cause was proposed.",
    stages: [
      { label: "Reproduce", status: "failed" },
      { label: "Locate", status: "pending" },
      { label: "Hypothesize", status: "pending" },
      { label: "Report", status: "pending" },
    ],
    evidence: [
      {
        file: "src/styles/tokens.css",
        note: "Muted text token is below the contrast target in light mode.",
      },
    ],
  },
];

export type PreviewRepairStatus = "Verified" | "Needs review" | "Failed";

export interface PreviewRepair {
  id: string;
  title: string;
  repoId: string;
  repoName: string;
  status: PreviewRepairStatus;
  testsPassed: number;
  testsTotal: number;
  filesChanged: number;
  additions: number;
  deletions: number;
  createdAt: string;
  duration: string;
  summary: string;
  diff: string;
  checks: { label: string; status: "passed" | "failed" | "pending" }[];
}

export const PREVIEW_REPAIRS: PreviewRepair[] = [
  {
    id: "rep-204",
    title: "Guard idempotency key reuse in ledger",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    status: "Verified",
    testsPassed: 86,
    testsTotal: 86,
    filesChanged: 3,
    additions: 42,
    deletions: 11,
    createdAt: "24 minutes ago",
    duration: "5m 40s",
    summary:
      "Preview patch adds a single lookup before ledger writes and rejects reused idempotency keys with a typed conflict response.",
    checks: [
      { label: "Reproduction confirmed", status: "passed" },
      { label: "Targeted tests pass", status: "passed" },
      { label: "Full regression suite passes", status: "passed" },
      { label: "Trusted harness unchanged", status: "passed" },
    ],
    diff: `@@ app/domain/ledger.py
-    if entry.charge_id in existing:
-        return False
+    if existing.get(entry.charge_id) == entry.entry_id:
+        return False
+    if entry.charge_id in existing:
+        raise IdempotencyConflict(entry.charge_id)`,
  },
  {
    id: "rep-201",
    title: "Apply retry delta once in checkout form",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    status: "Needs review",
    testsPassed: 132,
    testsTotal: 134,
    filesChanged: 2,
    additions: 28,
    deletions: 9,
    createdAt: "1 hour ago",
    duration: "4m 18s",
    summary:
      "Preview patch removes the duplicate optimistic update. Two snapshot tests still expect the old total and need review.",
    checks: [
      { label: "Reproduction confirmed", status: "passed" },
      { label: "Targeted tests pass", status: "passed" },
      { label: "Full regression suite passes", status: "pending" },
      { label: "Trusted harness unchanged", status: "passed" },
    ],
    diff: `@@ src/components/payment-form.tsx
-  const submitPayment = async () => {
-    if (pending) return;
-    setPending(true);
+  const submitPayment = useCallback(async () => {
+    if (pendingRef.current) return;
+    pendingRef.current = true;`,
  },
  {
    id: "rep-198",
    title: "Reject expired webhook signatures",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    status: "Failed",
    testsPassed: 84,
    testsTotal: 86,
    filesChanged: 1,
    additions: 15,
    deletions: 2,
    createdAt: "Yesterday",
    duration: "3m 52s",
    summary:
      "Preview patch rejects old signatures but two compatibility tests fail for the documented grace window.",
    checks: [
      { label: "Reproduction confirmed", status: "passed" },
      { label: "Targeted tests pass", status: "failed" },
      { label: "Full regression suite passes", status: "failed" },
      { label: "Trusted harness unchanged", status: "passed" },
    ],
    diff: `@@ app/api/webhooks.py
-    if timestamp < now - WINDOW:
+    if timestamp < now - WINDOW and not in_grace_window(timestamp):
         raise SignatureExpired()`,
  },
];

export type PreviewTestStatus = "Passed" | "Failed" | "Flaky";

export interface PreviewTestRun {
  id: string;
  suite: string;
  repoId: string;
  repoName: string;
  status: PreviewTestStatus;
  passed: number;
  failed: number;
  skipped: number;
  duration: string;
  startedAt: string;
  cases: { name: string; status: "Passed" | "Failed" | "Skipped"; duration: string }[];
}

export const PREVIEW_TEST_RUNS: PreviewTestRun[] = [
  {
    id: "test-901",
    suite: "payments-api · pytest",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    status: "Passed",
    passed: 86,
    failed: 0,
    skipped: 1,
    duration: "42s",
    startedAt: "20 minutes ago",
    cases: [
      { name: "test_charge_creates_ledger_entry", status: "Passed", duration: "0.14s" },
      { name: "test_idempotency_key_reuse_conflicts", status: "Passed", duration: "0.22s" },
      { name: "test_refund_partial_amount", status: "Passed", duration: "0.18s" },
      { name: "test_webhook_signature_replay", status: "Skipped", duration: "—" },
    ],
  },
  {
    id: "test-898",
    suite: "checkout-web · vitest",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    status: "Failed",
    passed: 132,
    failed: 2,
    skipped: 0,
    duration: "1m 08s",
    startedAt: "1 hour ago",
    cases: [
      { name: "applies retry delta once", status: "Failed", duration: "0.31s" },
      { name: "keeps cart badge in sync", status: "Passed", duration: "0.12s" },
      { name: "renders payment summary", status: "Passed", duration: "0.09s" },
      { name: "snapshot checkout totals", status: "Failed", duration: "0.27s" },
    ],
  },
  {
    id: "test-894",
    suite: "design-system · vitest",
    repoId: "design-system",
    repoName: "acme/design-system",
    status: "Flaky",
    passed: 63,
    failed: 1,
    skipped: 2,
    duration: "28s",
    startedAt: "Yesterday",
    cases: [
      { name: "renders button variants", status: "Passed", duration: "0.08s" },
      { name: "tooltip opens on focus", status: "Passed", duration: "0.11s" },
      { name: "toast viewport placement", status: "Failed", duration: "1.42s" },
      { name: "skeleton respects reduced motion", status: "Skipped", duration: "—" },
    ],
  },
];

export type PreviewAgentStatus = "Active" | "Paused" | "Draft";

export interface PreviewAgent {
  id: string;
  name: string;
  role: string;
  description: string;
  model: string;
  status: PreviewAgentStatus;
  runs: number;
  successRate: string;
  lastActive: string;
  tools: string[];
}

export const PREVIEW_AGENTS: PreviewAgent[] = [
  {
    id: "triage",
    name: "Triage agent",
    role: "Intake and scoping",
    description:
      "Classifies reports, finds the likely area of code and decides whether a run can continue.",
    model: "Local · qwen2.5-coder-7b",
    status: "Active",
    runs: 128,
    successRate: "94%",
    lastActive: "12 minutes ago",
    tools: ["Repository search", "Issue reader", "Run planner"],
  },
  {
    id: "archaeologist",
    name: "Code archaeologist",
    role: "Evidence gathering",
    description: "Traces symbols, call paths and recent changes to support or reject a hypothesis.",
    model: "Local · qwen2.5-coder-32b",
    status: "Active",
    runs: 96,
    successRate: "88%",
    lastActive: "18 minutes ago",
    tools: ["Symbol lookup", "Dependency graph", "Hybrid retrieval"],
  },
  {
    id: "patch-author",
    name: "Patch author",
    role: "Repair generation",
    description:
      "Writes a minimal patch and targeted tests against the pinned repository snapshot.",
    model: "Local · qwen2.5-coder-32b",
    status: "Active",
    runs: 74,
    successRate: "81%",
    lastActive: "24 minutes ago",
    tools: ["Patch editor", "Test writer", "Policy checks"],
  },
  {
    id: "verifier",
    name: "Verification reviewer",
    role: "Result review",
    description:
      "Summarizes test results and flags missing evidence. It cannot grant the verified label.",
    model: "Local · llama-3.3-70b",
    status: "Draft",
    runs: 0,
    successRate: "—",
    lastActive: "Not scheduled",
    tools: ["Test report reader", "Policy engine"],
  },
];
