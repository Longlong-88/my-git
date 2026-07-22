import { AppleSkeleton } from "@/components/ui/apple-skeleton";

export function PageLoading() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="w-full max-w-2xl">
        <AppleSkeleton variant="text" lines={8} />
      </div>
    </div>
  );
}
