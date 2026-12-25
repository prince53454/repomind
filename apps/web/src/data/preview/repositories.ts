export type PreviewRepoStatus = "Ready" | "Indexing" | "Review";

export interface PreviewRepoFile {
  path: string;
  language: string;
  symbols: number;
  size: string;
  updatedAt: string;
}

export interface PreviewHotspot {
  path: string;
  reason: string;
  churn: "Low" | "Medium" | "High";
  coverage: string;
}

export interface PreviewRepository {
  id: string;
  owner: string;
  name: string;
  description: string;
  language: string;
  framework: string;
  branch: string;
  commit: string;
  status: PreviewRepoStatus;
  files: number;
  symbols: number;
  chunks: number;
  dependencies: number;
  tests: number;
  lastIndexed: string;
  tags: string[];
  filesPreview: PreviewRepoFile[];
  hotspots: PreviewHotspot[];
}

export const PREVIEW_REPOSITORIES: PreviewRepository[] = [
  {
    id: "payments-api",
    owner: "acme",
    name: "payments-api",
    description: "Payment authorization, capture and refund API with a ledger-backed audit trail.",
    language: "Python",
    framework: "FastAPI",
    branch: "main",
    commit: "9f2c4a1",
    status: "Ready",
    files: 248,
    symbols: 1930,
    chunks: 4210,
    dependencies: 42,
    tests: 86,
    lastIndexed: "12 minutes ago",
    tags: ["Python", "FastAPI", "PostgreSQL"],
    filesPreview: [
      {
        path: "app/api/charges.py",
        language: "Python",
        symbols: 14,
        size: "8.4 KB",
        updatedAt: "2 hours ago",
      },
      {
        path: "app/domain/ledger.py",
        language: "Python",
        symbols: 21,
        size: "12.1 KB",
        updatedAt: "2 hours ago",
      },
      {
        path: "app/services/refunds.py",
        language: "Python",
        symbols: 11,
        size: "6.8 KB",
        updatedAt: "Yesterday",
      },
      {
        path: "app/api/webhooks.py",
        language: "Python",
        symbols: 9,
        size: "5.2 KB",
        updatedAt: "Yesterday",
      },
      {
        path: "tests/test_charges.py",
        language: "Python",
        symbols: 18,
        size: "9.7 KB",
        updatedAt: "2 hours ago",
      },
    ],
    hotspots: [
      {
        path: "app/domain/ledger.py",
        reason: "Dense conditionals around idempotency keys and retry paths.",
        churn: "High",
        coverage: "71%",
      },
      {
        path: "app/services/refunds.py",
        reason: "Refund state transitions span three service calls.",
        churn: "Medium",
        coverage: "78%",
      },
      {
        path: "app/api/webhooks.py",
        reason: "Signature verification repeats across two handlers.",
        churn: "Medium",
        coverage: "64%",
      },
    ],
  },
  {
    id: "checkout-web",
    owner: "acme",
    name: "checkout-web",
    description: "Customer checkout flow, cart state and payment confirmation interface.",
    language: "TypeScript",
    framework: "Next.js",
    branch: "main",
    commit: "3a81bd7",
    status: "Ready",
    files: 412,
    symbols: 2870,
    chunks: 5120,
    dependencies: 58,
    tests: 134,
    lastIndexed: "28 minutes ago",
    tags: ["TypeScript", "Next.js", "React"],
    filesPreview: [
      {
        path: "src/app/checkout/page.tsx",
        language: "TSX",
        symbols: 7,
        size: "6.1 KB",
        updatedAt: "40 minutes ago",
      },
      {
        path: "src/components/payment-form.tsx",
        language: "TSX",
        symbols: 16,
        size: "11.4 KB",
        updatedAt: "40 minutes ago",
      },
      {
        path: "src/hooks/use-cart.ts",
        language: "TypeScript",
        symbols: 12,
        size: "4.8 KB",
        updatedAt: "3 hours ago",
      },
      {
        path: "src/lib/api-client.ts",
        language: "TypeScript",
        symbols: 9,
        size: "3.6 KB",
        updatedAt: "Yesterday",
      },
      {
        path: "tests/checkout.spec.ts",
        language: "TypeScript",
        symbols: 22,
        size: "14.2 KB",
        updatedAt: "40 minutes ago",
      },
    ],
    hotspots: [
      {
        path: "src/components/payment-form.tsx",
        reason: "Retry handling duplicates the submit guard in two effects.",
        churn: "High",
        coverage: "82%",
      },
      {
        path: "src/hooks/use-cart.ts",
        reason: "Derived totals are recomputed after optimistic updates.",
        churn: "Medium",
        coverage: "88%",
      },
    ],
  },
  {
    id: "design-system",
    owner: "acme",
    name: "design-system",
    description: "Shared React components, tokens and documentation used by product teams.",
    language: "TypeScript",
    framework: "React",
    branch: "main",
    commit: "b07e5d2",
    status: "Indexing",
    files: 186,
    symbols: 1140,
    chunks: 1980,
    dependencies: 31,
    tests: 64,
    lastIndexed: "5 minutes ago",
    tags: ["TypeScript", "React", "Tokens"],
    filesPreview: [
      {
        path: "src/components/ui/button.tsx",
        language: "TSX",
        symbols: 8,
        size: "2.7 KB",
        updatedAt: "Today",
      },
      {
        path: "src/components/ui/dialog.tsx",
        language: "TSX",
        symbols: 10,
        size: "3.9 KB",
        updatedAt: "Today",
      },
      {
        path: "src/styles/tokens.css",
        language: "CSS",
        symbols: 0,
        size: "5.6 KB",
        updatedAt: "Yesterday",
      },
      {
        path: "src/components/ui/toast.tsx",
        language: "TSX",
        symbols: 12,
        size: "6.2 KB",
        updatedAt: "Yesterday",
      },
    ],
    hotspots: [
      {
        path: "src/styles/tokens.css",
        reason: "Color roles are duplicated across light and dark blocks.",
        churn: "Medium",
        coverage: "n/a",
      },
    ],
  },
];

export function getPreviewRepository(id: string): PreviewRepository | undefined {
  return PREVIEW_REPOSITORIES.find((repository) => repository.id === id);
}
