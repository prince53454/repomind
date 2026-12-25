import type { ReactNode } from "react";
import { FlaskConical } from "lucide-react";

import { cn } from "@/lib/utils";

interface PreviewBannerProps {
  children?: ReactNode;
  className?: string;
}

function PreviewBanner({ children, className }: PreviewBannerProps) {
  return (
    <div
      role="note"
      data-slot="preview-banner"
      className={cn(
        "flex items-start gap-2.5 rounded-lg border border-warning-border bg-warning-subtle px-3.5 py-2.5 text-xs leading-5 text-muted-foreground",
        className,
      )}
    >
      <FlaskConical
        aria-hidden="true"
        className="mt-0.5 size-3.5 shrink-0 text-warning"
        strokeWidth={1.75}
      />
      <p>
        <span className="font-medium text-foreground">Design preview.</span>{" "}
        {children ??
          "The records on this page are sample content for layout preview. They are not connected to a backend."}
      </p>
    </div>
  );
}

export { PreviewBanner };
export type { PreviewBannerProps };
