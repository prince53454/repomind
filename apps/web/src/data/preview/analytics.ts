export interface PreviewAnalyticsPeriod {
  key: "7d" | "30d" | "90d";
  label: string;
  metrics: { label: string; value: string; change: string; direction: "up" | "down" | "flat" }[];
  runVolume: { label: string; value: number }[];
  outcomes: { label: string; value: number; tone: "success" | "warning" | "danger" | "info" }[];
  repositoryActivity: { repo: string; runs: number; verified: string; avgTime: string }[];
}

export const PREVIEW_ANALYTICS_PERIODS: Record<"7d" | "30d" | "90d", PreviewAnalyticsPeriod> = {
  "7d": {
    key: "7d",
    label: "Last 7 days",
    metrics: [
      { label: "Debugging runs", value: "24", change: "+18%", direction: "up" },
      { label: "Verified repairs", value: "9", change: "+3", direction: "up" },
      { label: "Verification rate", value: "75%", change: "+4 pts", direction: "up" },
      { label: "Median time to verify", value: "5m 12s", change: "-38s", direction: "down" },
    ],
    runVolume: [
      { label: "Mon", value: 3 },
      { label: "Tue", value: 4 },
      { label: "Wed", value: 2 },
      { label: "Thu", value: 5 },
      { label: "Fri", value: 4 },
      { label: "Sat", value: 2 },
      { label: "Sun", value: 4 },
    ],
    outcomes: [
      { label: "Verified", value: 9, tone: "success" },
      { label: "Needs review", value: 8, tone: "warning" },
      { label: "Failed", value: 5, tone: "danger" },
      { label: "In progress", value: 2, tone: "info" },
    ],
    repositoryActivity: [
      { repo: "acme/payments-api", runs: 11, verified: "5", avgTime: "4m 50s" },
      { repo: "acme/checkout-web", runs: 9, verified: "4", avgTime: "5m 24s" },
      { repo: "acme/design-system", runs: 4, verified: "0", avgTime: "7m 02s" },
    ],
  },
  "30d": {
    key: "30d",
    label: "Last 30 days",
    metrics: [
      { label: "Debugging runs", value: "96", change: "+12%", direction: "up" },
      { label: "Verified repairs", value: "37", change: "+8", direction: "up" },
      { label: "Verification rate", value: "72%", change: "+2 pts", direction: "up" },
      { label: "Median time to verify", value: "5m 40s", change: "-1m 05s", direction: "down" },
    ],
    runVolume: [
      { label: "Week 1", value: 20 },
      { label: "Week 2", value: 24 },
      { label: "Week 3", value: 22 },
      { label: "Week 4", value: 30 },
    ],
    outcomes: [
      { label: "Verified", value: 37, tone: "success" },
      { label: "Needs review", value: 31, tone: "warning" },
      { label: "Failed", value: 21, tone: "danger" },
      { label: "In progress", value: 7, tone: "info" },
    ],
    repositoryActivity: [
      { repo: "acme/payments-api", runs: 42, verified: "18", avgTime: "5m 12s" },
      { repo: "acme/checkout-web", runs: 38, verified: "15", avgTime: "6m 08s" },
      { repo: "acme/design-system", runs: 16, verified: "4", avgTime: "7m 30s" },
    ],
  },
  "90d": {
    key: "90d",
    label: "Last 90 days",
    metrics: [
      { label: "Debugging runs", value: "271", change: "+34%", direction: "up" },
      { label: "Verified repairs", value: "102", change: "+21", direction: "up" },
      { label: "Verification rate", value: "69%", change: "+5 pts", direction: "up" },
      { label: "Median time to verify", value: "6m 02s", change: "-1m 44s", direction: "down" },
    ],
    runVolume: [
      { label: "Month 1", value: 78 },
      { label: "Month 2", value: 89 },
      { label: "Month 3", value: 104 },
    ],
    outcomes: [
      { label: "Verified", value: 102, tone: "success" },
      { label: "Needs review", value: 84, tone: "warning" },
      { label: "Failed", value: 62, tone: "danger" },
      { label: "In progress", value: 23, tone: "info" },
    ],
    repositoryActivity: [
      { repo: "acme/payments-api", runs: 118, verified: "48", avgTime: "5m 30s" },
      { repo: "acme/checkout-web", runs: 104, verified: "41", avgTime: "6m 18s" },
      { repo: "acme/design-system", runs: 49, verified: "13", avgTime: "7m 45s" },
    ],
  },
};
