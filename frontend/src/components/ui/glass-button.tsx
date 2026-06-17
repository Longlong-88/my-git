import * as React from "react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { type VariantProps } from "class-variance-authority";

type GlassButtonVariant = "filled" | "outlined" | "ghost";

const variantClasses: Record<GlassButtonVariant, string> = {
  filled:
    "bg-[var(--brand-accent)] text-white hover:bg-[var(--brand-accent-light)] border-transparent",
  outlined:
    "border-[var(--glass-border)] bg-[var(--glass-bg)] backdrop-blur-md hover:bg-white/90",
  ghost:
    "border-transparent bg-transparent hover:bg-white/40",
};

interface GlassButtonProps
  extends React.ComponentProps<typeof Button>,
    VariantProps<typeof Button> {
  variant?: "default" | "outline" | "secondary" | "ghost" | "destructive" | "link";
  glassVariant?: GlassButtonVariant;
}

export function GlassButton({
  className,
  glassVariant = "filled",
  variant,
  size,
  ...props
}: GlassButtonProps) {
  const glassClass = variantClasses[glassVariant];

  return (
    <motion.div
      className="inline-flex shrink-0"
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      transition={{ type: "spring", stiffness: 400, damping: 32 }}
    >
      <Button
        className={cn(
          "transition-colors duration-200",
          glassClass,
          className,
        )}
        variant={variant}
        size={size}
        {...props}
      />
    </motion.div>
  );
}
