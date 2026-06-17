import * as React from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

export function GlassInput({
  className,
  ...props
}: React.ComponentProps<typeof Input>) {
  return (
    <Input
      className={cn(
        "bg-[var(--glass-bg)] backdrop-blur-md border-[var(--glass-border)]",
        "focus-visible:border-[var(--brand-accent)] focus-visible:ring-[var(--brand-accent)]/20",
        "transition-all duration-200",
        className,
      )}
      {...props}
    />
  );
}
