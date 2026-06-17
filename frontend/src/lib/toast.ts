import { toast } from "sonner";

/**
 * glassmorphism 风格的 toast 样式 — 复用项目 S3 (最高层级) 设计令牌
 */
const glassStyles: React.CSSProperties = {
  background: "var(--s3-bg)",
  backdropFilter: "var(--s3-blur)",
  WebkitBackdropFilter: "var(--s3-blur)",
  border: "1px solid var(--s3-border)",
  borderRadius: "var(--radius-md)",
  boxShadow: "var(--s3-shadow)",
  color: "var(--foreground)",
  fontSize: "0.875rem",
  padding: "0.75rem 1rem",
  gap: "0.5rem",
};

export const notify = {
  success: (message: string) =>
    toast.success(message, {
      style: glassStyles,
      duration: 4000,
    }),

  error: (message: string) =>
    toast.error(message, {
      style: glassStyles,
      duration: 6000,
    }),

  info: (message: string) =>
    toast.info(message, {
      style: glassStyles,
      duration: 4000,
    }),
};
