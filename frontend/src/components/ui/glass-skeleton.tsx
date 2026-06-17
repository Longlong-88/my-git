import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

interface GlassSkeletonProps {
  className?: string;
  variant?: "text" | "card" | "chart" | "circle";
  lines?: number;
}

export function GlassSkeleton({
  className,
  variant = "text",
  lines = 3,
}: GlassSkeletonProps) {
  if (variant === "card") {
    return (
      <div className={cn("glass-surface space-y-4 p-5", className)}>
        <Skeleton className="h-4 w-2/3 animate-shimmer rounded" />
        <Skeleton className="h-8 w-1/2 animate-shimmer rounded" />
        <Skeleton className="h-3 w-full animate-shimmer rounded" />
      </div>
    );
  }

  if (variant === "chart") {
    return (
      <div className={cn("glass-surface space-y-3 p-5", className)}>
        <Skeleton className="h-4 w-1/3 animate-shimmer rounded" />
        <Skeleton className="h-48 w-full animate-shimmer rounded-lg" />
      </div>
    );
  }

  if (variant === "circle") {
    return (
      <Skeleton
        className={cn(
          "size-16 rounded-full animate-shimmer",
          className,
        )}
      />
    );
  }

  return (
    <div className={cn("glass-surface space-y-3 p-5", className)}>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton
          key={i}
          className={cn(
            "h-3 rounded animate-shimmer",
            i === lines - 1 ? "w-3/4" : "w-full",
          )}
        />
      ))}
    </div>
  );
}
