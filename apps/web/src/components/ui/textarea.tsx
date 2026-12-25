import type { ComponentProps } from "react";

import { fieldBase } from "@/components/ui/input";
import { cn } from "@/lib/utils";

function Textarea({ className, ...props }: ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(fieldBase, "flex min-h-24 px-3 py-2 leading-6", className)}
      {...props}
    />
  );
}

export { Textarea };
