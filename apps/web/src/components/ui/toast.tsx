"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { ReactNode } from "react";
import * as ToastPrimitive from "@radix-ui/react-toast";
import { AlertTriangle, CheckCircle2, Info, X, XCircle, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

type ToastVariant = "default" | "success" | "info" | "warning" | "error";

interface ToastAction {
  label: string;
  onClick: () => void;
}

interface ToastOptions {
  title: string;
  description?: string;
  variant?: ToastVariant;
  duration?: number;
  action?: ToastAction;
}

interface ToastItem extends ToastOptions {
  id: string;
  open: boolean;
}

interface ToastContextValue {
  toast: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
}

const TOAST_VARIANTS: Record<ToastVariant, { border: string; icon: string; Icon: LucideIcon }> = {
  default: { border: "border-border-strong", icon: "text-muted-foreground", Icon: Info },
  success: { border: "border-success-border", icon: "text-success", Icon: CheckCircle2 },
  info: { border: "border-info-border", icon: "text-info", Icon: Info },
  warning: { border: "border-warning-border", icon: "text-warning", Icon: AlertTriangle },
  error: { border: "border-danger-border", icon: "text-danger", Icon: XCircle },
};

const ToastContext = createContext<ToastContextValue | null>(null);
let toastCounter = 0;

function nextToastId(): string {
  toastCounter += 1;
  return `toast-${Date.now()}-${toastCounter}`;
}

function ToastProvider({
  children,
  defaultDuration = 5000,
}: {
  children: ReactNode;
  defaultDuration?: number;
}) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      for (const timer of timers.values()) {
        clearTimeout(timer);
      }
      timers.clear();
    };
  }, []);

  const dismiss = useCallback((id: string) => {
    setToasts((items) => items.map((item) => (item.id === id ? { ...item, open: false } : item)));
    const existing = timersRef.current.get(id);
    if (existing) {
      clearTimeout(existing);
    }
    const timer = setTimeout(() => {
      setToasts((items) => items.filter((item) => item.id !== id));
      timersRef.current.delete(id);
    }, 220);
    timersRef.current.set(id, timer);
  }, []);

  const toast = useCallback((options: ToastOptions) => {
    const id = nextToastId();
    setToasts((items) => [...items.slice(-2), { ...options, id, open: true }]);
    return id;
  }, []);

  const value = useMemo<ToastContextValue>(() => ({ toast, dismiss }), [toast, dismiss]);

  return (
    <ToastPrimitive.Provider swipeDirection="right" duration={defaultDuration}>
      <ToastContext.Provider value={value}>
        {children}
        {toasts.map((item) => {
          const variant = item.variant ?? "default";
          const { border, icon, Icon } = TOAST_VARIANTS[variant];
          return (
            <ToastPrimitive.Root
              key={item.id}
              open={item.open}
              duration={item.duration ?? defaultDuration}
              data-variant={variant}
              onOpenChange={(open) => {
                if (!open) {
                  dismiss(item.id);
                }
              }}
              className={cn(
                "pointer-events-auto relative flex w-full items-start gap-3 overflow-hidden rounded-xl border bg-popover p-4 text-popover-foreground shadow-popover animate-toast-in transition-opacity duration-200 data-[state=closed]:opacity-0",
                border,
              )}
            >
              <Icon aria-hidden="true" className={cn("mt-0.5 size-4 shrink-0", icon)} />
              <div className="min-w-0 flex-1 space-y-1">
                <ToastPrimitive.Title className="text-sm font-medium tracking-tight text-foreground">
                  {item.title}
                </ToastPrimitive.Title>
                {item.description && (
                  <ToastPrimitive.Description className="text-sm leading-5 text-muted-foreground">
                    {item.description}
                  </ToastPrimitive.Description>
                )}
              </div>
              {item.action && (
                <ToastPrimitive.Action
                  altText={item.action.label}
                  onClick={item.action.onClick}
                  className="shrink-0 rounded-md px-2 py-1 text-xs font-medium text-brand transition-colors hover:bg-brand-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {item.action.label}
                </ToastPrimitive.Action>
              )}
              <ToastPrimitive.Close
                type="button"
                aria-label="Dismiss notification"
                className="-mt-1 -mr-1 inline-flex size-7 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X aria-hidden="true" className="size-3.5" />
              </ToastPrimitive.Close>
            </ToastPrimitive.Root>
          );
        })}
        <ToastPrimitive.Viewport className="pointer-events-none fixed inset-x-0 bottom-0 z-[90] flex w-full flex-col gap-2 p-4 sm:inset-x-auto sm:right-0 sm:w-[24rem] sm:p-6" />
      </ToastContext.Provider>
    </ToastPrimitive.Provider>
  );
}

function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return context;
}

export { ToastProvider, useToast };
export type { ToastAction, ToastContextValue, ToastOptions, ToastVariant };
