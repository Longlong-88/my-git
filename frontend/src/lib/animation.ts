// Apple-inspired animation tokens
// Spring configs for framer-motion

export const springs = {
  gentle: { type: "spring" as const, stiffness: 200, damping: 24 },
  snappy: { type: "spring" as const, stiffness: 400, damping: 32 },
  bouncy: { type: "spring" as const, stiffness: 300, damping: 16 },
};

// Stagger delays in seconds
export const stagger = {
  fast: 0.03,
  normal: 0.05,
  slow: 0.08,
};

// Duration tokens
export const duration = {
  micro: 0.12,
  quick: 0.2,
  normal: 0.3,
  slow: 0.5,
};

// Apple-style cubic-bezier easings
export const easing = {
  apple: [0.25, 0.1, 0.25, 1] as const,
  decelerate: [0.0, 0.0, 0.2, 1] as const,
  accelerate: [0.4, 0.0, 1, 1] as const,
};

// Shared fade-in-up variant
export const fadeInUp = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.35, ease: easing.apple },
};

// Staggered children container
export const staggerContainer = (delay = stagger.normal) => ({
  animate: { transition: { staggerChildren: delay } },
});

// Fade-in variants for list items
export const listItem = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
};

// Scale-in for cards
export const scaleIn = {
  initial: { opacity: 0, scale: 0.97 },
  animate: { opacity: 1, scale: 1 },
  transition: { duration: 0.3, ease: easing.apple },
};
