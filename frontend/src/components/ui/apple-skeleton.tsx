import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

interface AppleSkeletonProps {
  className?: string;
  variant?: "text" | "card" | "chart" | "circle";
  lines?: number;
}

export function AppleSkeleton({
  className,
  variant = "text",
  lines = 3,
}: AppleSkeletonProps) {
  if (variant === "card") {
    return (
      <div className={cn("rounded-[16px] space-y-4 p-5", className)} style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
        <Skeleton className="h-4 w-2/3 animate-pulse rounded" />
        <Skeleton className="h-8 w-1/2 animate-pulse rounded" />
        <Skeleton className="h-3 w-full animate-pulse rounded" />
      </div>
    );
  }

  if (variant === "chart") {
    return (
      <div className={cn("rounded-[16px] space-y-3 p-5", className)} style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
        <Skeleton className="h-4 w-1/3 animate-pulse rounded" />
        <Skeleton className="h-48 w-full animate-pulse rounded-lg" />
      </div>
    );
  }

  if (variant === "circle") {
    return (
      <Skeleton className={cn("size-16 rounded-full animate-pulse", className)} />
    );
  }

  return (
    <div className={cn("rounded-[16px] space-y-3 p-5", className)} style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton
          key={i}
          className={cn("h-3 rounded animate-pulse", i === lines - 1 ? "w-3/4" : "w-full")}
        />
      ))}
    </div>
  );
}
