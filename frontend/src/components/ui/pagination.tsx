import { cn } from "@/lib/utils";
import { ChevronLeft, ChevronRight } from "lucide-react";

/**
 * Pagination — Apple HIG 简洁分页器
 *
 * 手册 1.8 规范：
 * - 左侧：「共 N 条记录」灰色小字
 * - 右侧：上一页 / 下一页按钮 + 当前页码
 * - 按钮：1px 细边框 + 4px 圆角
 * - 禁用态：opacity 0.4 + cursor not-allowed
 */
export interface PaginationProps {
  /** 当前页码（1-based） */
  page: number;
  /** 每页条数 */
  pageSize: number;
  /** 总记录数 */
  total: number;
  /** 翻页回调 */
  onChange: (page: number) => void;
  className?: string;
}

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
  className,
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const hasPrev = page > 1;
  const hasNext = page < totalPages;

  return (
    <div
      className={cn(
        "flex items-center justify-between",
        className,
      )}
    >
      {/* 左侧：总记录数 */}
      <span className="text-[12.5px] text-[var(--text-secondary,#86868b)]">
        共 {total.toLocaleString()} 条记录
      </span>

      {/* 右侧：翻页按钮 */}
      <div className="flex items-center gap-2">
        <button
          onClick={() => hasPrev && onChange(page - 1)}
          disabled={!hasPrev}
          className={cn(
            "inline-flex items-center gap-1 px-2.5 py-[5px] text-[12px] font-medium rounded-[4px] border border-[var(--border-light,rgba(0,0,0,0.06))]",
            "transition-all duration-[0.12s]",
            "hover:bg-[var(--bg-hover,rgba(0,0,0,0.03))] hover:text-[var(--text-primary,#1d1d1f)]",
            "disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent",
            "text-[var(--text-secondary,#86868b)]",
          )}
          aria-label="上一页"
        >
          <ChevronLeft className="size-3.5" />
          <span className="hidden sm:inline">上一页</span>
        </button>

        {/* 当前页码 */}
        <span
          className="text-[12.5px] tabular-nums text-[var(--text-secondary,#86868b)] min-w-[3ch] text-center select-none"
        >
          {page} / {totalPages}
        </span>

        <button
          onClick={() => hasNext && onChange(page + 1)}
          disabled={!hasNext}
          className={cn(
            "inline-flex items-center gap-1 px-2.5 py-[5px] text-[12px] font-medium rounded-[4px] border border-[var(--border-light,rgba(0,0,0,0.06))]",
            "transition-all duration-[0.12s]",
            "hover:bg-[var(--bg-hover,rgba(0,0,0,0.03))] hover:text-[var(--text-primary,#1d1d1f)]",
            "disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent",
            "text-[var(--text-secondary,#86868b)]",
          )}
          aria-label="下一页"
        >
          <span className="hidden sm:inline">下一页</span>
          <ChevronRight className="size-3.5" />
        </button>
      </div>
    </div>
  );
}
