import { StatusDisplay } from "@/components/status-display";

interface ErrorStateProps {
  title?: string;
  description?: string;
  retryLabel?: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorState({
  title,
  description,
  retryLabel,
  onRetry,
  className,
}: ErrorStateProps) {
  return (
    <StatusDisplay
      variant="error"
      title={title}
      description={description}
      actionLabel={retryLabel}
      onAction={onRetry}
      className={className}
    />
  );
}
