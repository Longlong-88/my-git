import { GlassSkeleton } from "@/components/ui/glass-skeleton";

export function PageLoading() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="w-full max-w-2xl">
        <GlassSkeleton variant="text" lines={8} />
      </div>
    </div>
  );
}
