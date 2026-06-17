import * as React from "react";
import { motion } from "framer-motion";
import { Toggle } from "@/components/ui/toggle";
import { cn } from "@/lib/utils";

export function GlassToggle({
  className,
  ...props
}: React.ComponentProps<typeof Toggle>) {
  return (
    <motion.div
      className="inline-flex shrink-0"
      whileTap={{ scale: 0.95 }}
      transition={{ type: "spring", stiffness: 400, damping: 25 }}
    >
      <Toggle
        className={cn(
          "glass-surface data-[state=on]:bg-[var(--brand-accent)]/15 data-[state=on]:text-[var(--brand-accent)] data-[state=on]:border-[var(--brand-accent)]/30",
          "transition-colors duration-200",
          className,
        )}
        {...props}
      />
    </motion.div>
  );
}
