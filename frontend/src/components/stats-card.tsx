import * as React from "react";
import { useEffect, useRef, useState } from "react";
import { motion, useMotionValue, useTransform, animate as fmAnimate } from "framer-motion";
import { AppleCard } from "@/components/ui/apple-card";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Minus } from "lucide-react";

interface StatsCardProps {
  title: string;
  value: string | number;
  change?: number;
  changeLabel?: string;
  icon?: React.ReactNode;
  accentColor?: "default" | "blue" | "purple" | "green" | "orange";
  className?: string;
  countUp?: boolean;
  testId?: string;
}

const accentMap = {
  default: "text-foreground",
  blue: "text-[var(--brand-accent)]",
  purple: "text-purple-500",
  green: "text-[var(--color-success)]",
  orange: "text-[var(--color-warning)]",
};

function CountUpValue({ value }: { value: number }) {
  const motionVal = useMotionValue(0);
  const rounded = useTransform(motionVal, (v) => Math.round(v).toLocaleString());
  const prevValue = useRef(0);
  const [flash, setFlash] = useState<"up" | "down" | null>(null);

  useEffect(() => {
    if (prevValue.current !== 0 && prevValue.current !== value) {
      setFlash(value > prevValue.current ? "up" : "down");
      const timer = setTimeout(() => setFlash(null), 600);
      fmAnimate(motionVal, value, { duration: 0.6, ease: [0.25, 0.1, 0.25, 1] });
      prevValue.current = value;
      return () => clearTimeout(timer);
    }
    fmAnimate(motionVal, value, { duration: 0.6, ease: [0.25, 0.1, 0.25, 1] });
    prevValue.current = value;
  }, [value, motionVal]);

  return (
    <motion.span
      animate={
        flash === "up"
          ? { scale: [1, 1.04, 1] }
          : flash === "down"
            ? { scale: [1, 0.97, 1] }
            : {}
      }
      transition={{ duration: 0.3 }}
      className={
        flash === "up"
          ? "text-[var(--color-success)]"
          : flash === "down"
            ? "text-[var(--color-danger)]"
            : ""
      }
    >
      {rounded}
    </motion.span>
  );
}

export function StatsCard({
  title,
  value,
  change,
  changeLabel,
  icon,
  accentColor = "default",
  className,
  countUp = true,
  testId,
}: StatsCardProps) {
  const numericValue = typeof value === "string" ? parseFloat(value.replace(/[^0-9.-]/g, "")) : value;
  const canCountUp = countUp && !isNaN(numericValue);
  const displayValue = typeof value === "string" && isNaN(numericValue) ? value : undefined;

  const TrendIcon = change != null
    ? change > 0 ? TrendingUp : change < 0 ? TrendingDown : Minus
    : null;

  const trendColor = change != null
    ? change > 0 ? "text-[var(--color-success)]" : change < 0 ? "text-[var(--color-danger)]" : "text-muted-foreground"
    : "";

  return (
    <AppleCard className={cn("flex flex-col gap-2", className)} variant="interactive" data-testid={testId}>
      <div className="flex items-center justify-between">
        <span className="text-sm text-muted-foreground">{title}</span>
        {icon && (
          <div className="size-8 flex items-center justify-center rounded-lg" style={{ background: "var(--bg-surface-2)" }}>
            {icon}
          </div>
        )}
      </div>
      <div className={cn("text-3xl font-semibold tabular-nums", accentMap[accentColor])}>
        {canCountUp ? (
          <CountUpValue value={numericValue} />
        ) : (
          displayValue || value
        )}
      </div>
      {change != null && (
        <div className={cn("flex items-center gap-1 text-xs", trendColor)}>
          {TrendIcon && <TrendIcon className="size-3" />}
          <span>
            {change > 0 ? "+" : ""}{change.toFixed(1)}%
          </span>
          {changeLabel && (
            <span className="text-muted-foreground ml-1">{changeLabel}</span>
          )}
        </div>
      )}
    </AppleCard>
  );
}
