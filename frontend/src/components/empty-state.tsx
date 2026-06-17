import { StatusDisplay } from "@/components/status-display";
import type { ComponentProps } from "react";

export function EmptyState(props: ComponentProps<typeof StatusDisplay>) {
  return <StatusDisplay variant="empty" {...props} />;
}
