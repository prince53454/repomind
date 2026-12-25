export type PreviewKnowledgeType = "Code symbol" | "Doc" | "API contract" | "Run note";

export interface PreviewKnowledgeEntry {
  id: string;
  title: string;
  type: PreviewKnowledgeType;
  repoId: string;
  repoName: string;
  source: string;
  updatedAt: string;
  tags: string[];
  references: number;
  summary: string;
  snippet: string;
}

export const PREVIEW_KNOWLEDGE: PreviewKnowledgeEntry[] = [
  {
    id: "kn-1",
    title: "record_charge()",
    type: "Code symbol",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    source: "app/domain/ledger.py",
    updatedAt: "2 hours ago",
    tags: ["ledger", "idempotency", "payments"],
    references: 14,
    summary: "Writes one ledger entry per charge and returns false when the charge already exists.",
    snippet: "def record_charge(entry: LedgerEntry, existing: dict[str, str]) -> bool:",
  },
  {
    id: "kn-2",
    title: "POST /charges/{id}/capture",
    type: "API contract",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    source: "openapi.json · Charges",
    updatedAt: "Yesterday",
    tags: ["openapi", "charges", "capture"],
    references: 9,
    summary:
      "Captures an authorized charge. Returns a conflict when the idempotency key was already used.",
    snippet: "POST /api/v1/charges/{charge_id}/capture → 200 | 409",
  },
  {
    id: "kn-3",
    title: "Checkout retry behaviour",
    type: "Doc",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    source: "docs/checkout/retries.md",
    updatedAt: "3 hours ago",
    tags: ["checkout", "retries", "state"],
    references: 7,
    summary:
      "Explains how the checkout form keeps a single pending request and how totals are derived.",
    snippet: "A retry must not apply the same optimistic cart delta twice.",
  },
  {
    id: "kn-4",
    title: "useCart()",
    type: "Code symbol",
    repoId: "checkout-web",
    repoName: "acme/checkout-web",
    source: "src/hooks/use-cart.ts",
    updatedAt: "3 hours ago",
    tags: ["cart", "react", "hook"],
    references: 11,
    summary: "Holds cart lines in local state and derives the total from quantity and unit price.",
    snippet: "export function useCart(initial: CartLine[]): CartState",
  },
  {
    id: "kn-5",
    title: "Webhook signature replay",
    type: "Run note",
    repoId: "payments-api",
    repoName: "acme/payments-api",
    source: "dbg-4818 · evidence",
    updatedAt: "1 hour ago",
    tags: ["webhooks", "signature", "replay"],
    references: 4,
    summary: "Notes that two webhook handlers serialize the signing payload in a different order.",
    snippet: "Signature check fails when both handlers share a timestamp window.",
  },
  {
    id: "kn-6",
    title: "Design token roles",
    type: "Doc",
    repoId: "design-system",
    repoName: "acme/design-system",
    source: "docs/tokens.md",
    updatedAt: "Yesterday",
    tags: ["tokens", "themes", "accessibility"],
    references: 6,
    summary: "Maps semantic color roles to light and dark values and lists contrast targets.",
    snippet: "Use --muted-foreground for helper text, never raw palette steps.",
  },
];
