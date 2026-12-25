import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const statusIndicatorVariants = cva(
  "inline-flex w-fit items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] leading-4 font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        success: "border-success-border bg-success-subtle text-success",
        warning: "border-warning-border bg-warning-subtle text-warning",
        danger: "border-danger-border bg-danger-subtle text-danger",
        info: "border-info-border bg-info-subtle text-info",
        neutral: "border-border-strong bg-secondary text-secondary-foreground",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  },
);

type StatusTone = "success" | "warning" | "danger" | "info" | "neutral";

const DOT_CLASS: Record<StatusTone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
  neutral: "bg-muted-foreground",
};

type StatusIndicatorProps = ComponentProps<"span"> &
  VariantProps<typeof statusIndicatorVariants> & {
    label: string;
    pulse?: boolean;
    showDot?: boolean;
  };

function StatusIndicator({
  className,
  variant,
  label,
  pulse = false,
  showDot = true,
  ...props
}: StatusIndicatorProps) {
  const tone: StatusTone = variant ?? "neutral";

  return (
    <span
      data-slot="status-indicator"
      className={cn(statusIndicatorVariants({ variant }), className)}
      {...props}
    >
      {showDot && (
        <span aria-hidden="true" className="relative flex size-1.5">
          {pulse && (
            <span
              className={cn(
                "absolute inline-flex size-full animate-ping rounded-full opacity-60",
                DOT_CLASS[tone],
              )}
            />
          )}
          <span className={cn("relative inline-flex size-1.5 rounded-full", DOT_CLASS[tone])} />
        </span>
      )}
      {label}
    </span>
  );
}

export { StatusIndicator, statusIndicatorVariants };
export type { StatusIndicatorProps };
