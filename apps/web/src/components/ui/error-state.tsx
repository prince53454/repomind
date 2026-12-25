import type { ComponentProps, ReactNode } from "react";
import { AlertTriangle } from "lucide-react";

import { cn } from "@/lib/utils";

type ErrorStateProps = Omit<ComponentProps<"div">, "title"> & {
  title: string;
  description?: string;
  action?: ReactNode;
};

function ErrorState({ title, description, action, className, ...props }: ErrorStateProps) {
  return (
    <div
      role="alert"
      data-slot="error-state"
      className={cn(
        "flex flex-col gap-3 rounded-lg border border-danger-border bg-danger-subtle p-4 sm:flex-row sm:items-start sm:justify-between",
        className,
      )}
      {...props}
    >
      <div className="flex items-start gap-3">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-lg border border-danger-border bg-card text-danger">
          <AlertTriangle aria-hidden="true" className="size-4" strokeWidth={1.75} />
        </div>
        <div className="space-y-1">
          <h3 className="text-sm font-semibold tracking-tight text-foreground">{title}</h3>
          {description && <p className="text-sm leading-6 text-muted-foreground">{description}</p>}
        </div>
      </div>
      {action && <div className="flex shrink-0 flex-wrap gap-2 sm:pl-4">{action}</div>}
    </div>
  );
}

export { ErrorState };
export type { ErrorStateProps };
