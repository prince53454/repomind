export type PreviewSeverity = "High" | "Medium" | "Low";

export interface PreviewFinding {
  id: string;
  title: string;
  severity: PreviewSeverity;
  category: string;
  repoId: string;
  repoName: string;
  file: string;
  status: "Open" | "In review" | "Resolved";
  detectedAt: string;
  description: string;
  recommendation: string;
}

export const PREVIEW_FINDINGS: PreviewFinding[] = [
  {
    id: "find-31",
    title: "Webhook payload is parsed before signature check",
    severity: "High",
    category: "Input validation",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    file: "app/api/webhooks.py",
    status: "Open",
    detectedAt: "2 hours ago",
    description:
      "Preview review notes that the JSON body is decoded before the signature is verified, so malformed input reaches the parser first.",
    recommendation: "Verify the raw body signature before JSON decoding and return 401 on failure.",
  },
  {
    id: "find-29",
    title: "Refund amount is logged in plain text",
    severity: "Medium",
    category: "Sensitive data",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    file: "app/services/refunds.py",
    status: "In review",
    detectedAt: "Yesterday",
    description:
      "Preview review found a debug log line that writes the full refund payload, including customer references.",
    recommendation: "Log only the refund identifier and use the shared redaction filter.",
  },
  {
    id: "find-26",
    title: "Client-side retry has no upper bound",
    severity: "Low",
    category: "Resilience",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    file: "src/components/payment-form.tsx",
    status: "Open",
    detectedAt: "Yesterday",
    description:
      "Preview review found that the payment retry path can loop when the server keeps returning 503.",
    recommendation: "Limit retries and show a recovery action after the third attempt.",
  },
  {
    id: "find-22",
    title: "Muted token below light-theme contrast target",
    severity: "Medium",
    category: "Accessibility",
    repoId: "design-system",
    repoName: "acme/design-system",
    file: "src/styles/tokens.css",
    status: "Resolved",
    detectedAt: "3 days ago",
    description:
      "Preview review measured helper text at 4.1:1 on the light background, below the 4.5:1 target.",
    recommendation: "Darken the light muted-foreground token and keep dark mode unchanged.",
  },
];
