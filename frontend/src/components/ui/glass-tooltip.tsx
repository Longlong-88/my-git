import * as React from "react";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

interface GlassTooltipProps {
  content: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  side?: "top" | "bottom" | "left" | "right";
}

export function GlassTooltip({
  content,
  children,
  className,
  side = "top",
}: GlassTooltipProps) {
  return (
    <Tooltip>
      <TooltipTrigger>{children}</TooltipTrigger>
      <TooltipContent
        side={side}
        className={cn(
          "glass-surface !bg-[var(--glass-bg)] text-foreground border-[var(--glass-border)]",
          className,
        )}
      >
        {content}
      </TooltipContent>
    </Tooltip>
  );
}
