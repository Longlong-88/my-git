import { useRef, useCallback, type ReactNode } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { cn } from "@/lib/utils";

/** 列定义 */
export interface VirtualColumn<T> {
  key: string;
  header: string;
  width?: number;
  minWidth?: number;
  maxWidth?: number;
  /** 自定义渲染，默认用 item[dataKey] */
  render?: (item: T, index: number) => ReactNode;
  className?: string;
}

interface VirtualTableProps<T> {
  columns: VirtualColumn<T>[];
  data: T[];
  rowHeight?: number;
  /** 表格容器的最大高度 (超出后滚动) */
  maxHeight?: number | string;
  /** 行点击回调 */
  onRowClick?: (item: T, index: number) => void;
  /** 头部固定行数 (默认 1) */
  headerRows?: number;
  emptyText?: string;
  className?: string;
}

/** 虚拟滚动表格 — 适用于大数据量场景的 windowing 列表 */
export function VirtualTable<T>({
  columns,
  data,
  rowHeight = 44,
  maxHeight = 500,
  onRowClick,
  emptyText = "暂无数据",
  className,
}: VirtualTableProps<T>) {
  const scrollRef = useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: data.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: useCallback(() => rowHeight, [rowHeight]),
    overscan: 10,
  });

  const totalWidth = columns.reduce(
    (sum, col) => sum + (col.width ?? 150),
    0,
  );

  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-sm text-muted-foreground">
        {emptyText}
      </div>
    );
  }

  return (
    <div
      ref={scrollRef}
      className={cn("overflow-auto rounded-lg border border-[var(--glass-border)]", className)}
      style={{ maxHeight }}
    >
      {/* 表头 -- 粘性 */}
      <div
        className="sticky top-0 z-10 flex bg-[var(--glass-bg)] backdrop-blur-xl border-b border-[var(--glass-border)]"
        style={{ minWidth: totalWidth }}
      >
        {columns.map((col) => (
          <div
            key={col.key}
            className="px-4 py-2.5 text-xs font-medium text-muted-foreground tracking-wide uppercase shrink-0"
            style={{
              width: col.width ?? 150,
              minWidth: col.minWidth,
              maxWidth: col.maxWidth,
            }}
          >
            {col.header}
          </div>
        ))}
      </div>

      {/* 虚拟化行 */}
      <div
        style={{
          height: `${virtualizer.getTotalSize()}px`,
          width: "100%",
          position: "relative",
          minWidth: totalWidth,
        }}
      >
        {virtualizer.getVirtualItems().map((virtualRow) => {
          const item = data[virtualRow.index];
          const isLast = virtualRow.index === data.length - 1;

          return (
            <div
              key={virtualRow.key}
              data-index={virtualRow.index}
              ref={virtualizer.measureElement}
              className={cn(
                "absolute top-0 left-0 flex w-full items-center transition-colors duration-100",
                onRowClick && "cursor-pointer hover:bg-white/5",
                !isLast && "border-b border-[var(--glass-border)]/50",
              )}
              style={{
                height: `${virtualRow.size}px`,
                transform: `translateY(${virtualRow.start}px)`,
              }}
              onClick={() => onRowClick?.(item, virtualRow.index)}
            >
              {columns.map((col) => (
                <div
                  key={col.key}
                  className={cn("px-4 py-2 text-sm truncate shrink-0", col.className)}
                  style={{
                    width: col.width ?? 150,
                    minWidth: col.minWidth,
                    maxWidth: col.maxWidth,
                  }}
                >
                  {col.render
                    ? col.render(item, virtualRow.index)
                    : String((item as Record<string, unknown>)[col.key] ?? "-")}
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}
