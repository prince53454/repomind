export interface PreviewCodeFile {
  id: string;
  repoId: string;
  path: string;
  language: string;
  summary: string;
  symbols: string[];
  content: string;
}

export const PREVIEW_CODE_FILES: PreviewCodeFile[] = [
  {
    id: "payments-ledger",
    repoId: "payments-api",
    path: "app/domain/ledger.py",
    language: "Python",
    summary: "Ledger entries and idempotency guards for charge capture.",
    symbols: ["LedgerEntry", "record_charge", "idempotency_key"],
    content: `from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class LedgerEntry:
    entry_id: str
    charge_id: str
    amount_minor: int
    currency: str
    created_at: datetime

def record_charge(entry: LedgerEntry, existing: dict[str, str]) -> bool:
    """Return True when the charge was written to the ledger."""
    if entry.charge_id in existing:
        return False
    existing[entry.charge_id] = entry.entry_id
    return True`,
  },
  {
    id: "payments-charges",
    repoId: "payments-api",
    path: "app/api/charges.py",
    language: "Python",
    summary: "HTTP handlers for charge creation and capture.",
    symbols: ["create_charge", "capture_charge", "ChargeRequest"],
    content: `from fastapi import APIRouter, Depends

router = APIRouter(prefix="/charges", tags=["charges"])

@router.post("")
async def create_charge(payload: ChargeRequest, service=Depends(get_charge_service)):
    """Create a pending charge and return its identifier."""
    charge = await service.authorize(payload)
    return {"id": charge.id, "status": charge.status}

@router.post("/{charge_id}/capture")
async def capture_charge(charge_id: str, service=Depends(get_charge_service)):
    """Capture a previously authorized charge."""
    return await service.capture(charge_id)`,
  },
  {
    id: "checkout-form",
    repoId: "checkout-web",
    path: "src/components/payment-form.tsx",
    language: "TSX",
    summary: "Checkout payment form with retry handling and validation.",
    symbols: ["PaymentForm", "submitPayment", "retryGuard"],
    content: `"use client";

export function PaymentForm({ amount }: { amount: number }) {
  const [pending, setPending] = useState(false);
  const submitPayment = async () => {
    if (pending) return;
    setPending(true);
    try {
      await submitCheckout(amount);
    } finally {
      setPending(false);
    }
  };
  return (
    <form onSubmit={(event) => { event.preventDefault(); void submitPayment(); }}>
      <PaymentFields amount={amount} />
    </form>
  );
}`,
  },
  {
    id: "checkout-cart",
    repoId: "checkout-web",
    path: "src/hooks/use-cart.ts",
    language: "TypeScript",
    summary: "Cart state hook with optimistic quantity updates.",
    symbols: ["useCart", "CartLine", "applyQuantityChange"],
    content: `export interface CartLine {
  sku: string;
  quantity: number;
  unitPrice: number;
}

export function useCart(initial: CartLine[]) {
  const [lines, setLines] = useState(initial);
  const total = lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPrice,
    0,
  );
  return { lines, total, setLines };
}`,
  },
  {
    id: "design-button",
    repoId: "design-system",
    path: "src/components/ui/button.tsx",
    language: "TSX",
    summary: "Shared button primitive with variants and loading state.",
    symbols: ["Button", "buttonVariants", "ButtonProps"],
    content: `import { cva, type VariantProps } from "class-variance-authority";

export const buttonVariants = cva(
  "inline-flex items-center justify-center rounded-md text-sm font-medium",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90",
        outline: "border border-border-strong bg-transparent hover:bg-accent",
      },
    },
  },
);`,
  },
];

export function getPreviewCodeFiles(repoId: string): PreviewCodeFile[] {
  return PREVIEW_CODE_FILES.filter((file) => file.repoId === repoId);
}
