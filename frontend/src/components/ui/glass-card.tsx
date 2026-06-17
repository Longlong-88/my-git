import * as React from "react";
import { motion, type HTMLMotionProps, type TargetAndTransition } from "framer-motion";
import { cn } from "@/lib/utils";
import { fadeInUp } from "@/lib/animation";

type Elevation = 1 | 2 | 3;
type HoverEffect = "none" | "lift" | "glow";

interface GlassCardProps extends HTMLMotionProps<"div"> {
  children: React.ReactNode;
  elevation?: Elevation;
  hover?: HoverEffect;
}

const surfaceMap: Record<Elevation, string> = {
  1: "glass-surface rounded-xl",
  2: "glass-surface-2 rounded-xl relative",
  3: "glass-surface-3 rounded-xl relative",
};

const hoverMap: Record<Exclude<HoverEffect, "none">, TargetAndTransition> = {
  lift: { y: -2, transition: { type: "spring", stiffness: 400, damping: 32 } },
  glow: {
    y: -2,
    boxShadow: "0 4px 8px rgba(0, 0, 0, 0.08), 0 12px 32px rgba(0, 0, 0, 0.08), inset 0 0 0 1px rgba(0, 113, 227, 0.08)",
    transition: { type: "spring", stiffness: 400, damping: 32 },
  },
};

export function GlassCard({
  className,
  children,
  elevation = 1,
  hover = "none",
  ...props
}: GlassCardProps) {
  return (
    <motion.div
      className={cn(surfaceMap[elevation], "p-5", className)}
      variants={fadeInUp}
      initial="initial"
      animate="animate"
      whileHover={hover !== "none" ? hoverMap[hover] : undefined}
      {...props}
    >
      {children}
    </motion.div>
  );
}

export function GlassPanel({
  className,
  children,
  elevation = 1,
  hover = "none",
  ...props
}: GlassCardProps) {
  return (
    <motion.div
      className={cn(surfaceMap[elevation], "p-6", className)}
      variants={fadeInUp}
      initial="initial"
      animate="animate"
      whileHover={hover !== "none" ? hoverMap[hover] : undefined}
      {...props}
    >
      {children}
    </motion.div>
  );
}
