import { useState, useMemo, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import {
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  Search,
  X,
  Columns3,
} from "lucide-react";

// ── 类型定义 ──────────────────────────────────────────────────────────────────

export interface DataTableColumn<T> {
  key: string;
  header: string;
  sortable?: boolean;
  sortKey?: string;
  width?: string | number;
  minWidth?: string | number;
  className?: string;
  headerClassName?: string;
  render: (item: T) => React.ReactNode;
}

export interface DataTableProps<T> {
  data: T[];
  columns: DataTableColumn<T>[];
  keyExtractor: (item: T) => string | number;
  onRowClick?: (item: T) => void;
  /** 行选择 */
  selectable?: boolean;
  selectedIds?: Set<string | number>;
  onSelectionChange?: (ids: Set<string | number>) => void;
  /** 搜索 */
  searchable?: boolean;
  searchPlaceholder?: string;
  searchFields?: string[];
  /** 状态 */
  loading?: boolean;
  skeletonRows?: number;
  emptyMessage?: string;
  emptyDescription?: string;
  /** 样式 */
  className?: string;
  maxHeight?: string | number;
  /** 禁用行入场动画（大数据量场景建议开启） */
  disableRowAnimation?: boolean;
  /** 是否显示底部条数统计（默认 true） */
  showFooterCount?: boolean;
  /** 测试 */
  testId?: string;
}

// ── 排序状态 ──────────────────────────────────────────────────────────────────

interface SortState {
  key: string;
  direction: "asc" | "desc";
}

// ── 组件 ─────────────────────────────────────────────────────────────────────

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function DataTable<T extends Record<string, any>>({
  data,
  columns,
  keyExtractor,
  onRowClick,
  selectable = false,
  selectedIds,
  onSelectionChange,
  searchable = false,
  searchPlaceholder,
  searchFields,
  loading = false,
  skeletonRows = 8,
  emptyMessage,
  emptyDescription,
  className,
  maxHeight,
  disableRowAnimation = false,
  showFooterCount = true,
  testId,
}: DataTableProps<T>) {
  const { t } = useTranslation();
  const [sort, setSort] = useState<SortState | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [visibleColumns, setVisibleColumns] = useState<Set<string> | null>(null);
  const [showColumnMenu, setShowColumnMenu] = useState(false);

  // ── 搜索过滤 ──────────────────────────────────────────────────────────────
  const filtered = useMemo(() => {
    if (!searchQuery.trim() || !searchFields?.length) return data;
    const q = searchQuery.toLowerCase();
    return data.filter((item) =>
      searchFields.some((field) => {
        const val = item[field];
        return val != null && String(val).toLowerCase().includes(q);
      }),
    );
  }, [data, searchQuery, searchFields]);

  // ── 排序 ──────────────────────────────────────────────────────────────────
  const sorted = useMemo(() => {
    if (!sort) return filtered;
    return [...filtered].sort((a, b) => {
      const aVal = a[sort.key];
      const bVal = b[sort.key];
      if (aVal == null && bVal == null) return 0;
      if (aVal == null) return 1;
      if (bVal == null) return -1;

      if (typeof aVal === "number" && typeof bVal === "number") {
        const cmp = aVal - bVal;
        return sort.direction === "asc" ? cmp : -cmp;
      } else if (typeof aVal === "string" && typeof bVal === "string") {
        const cmp = aVal.localeCompare(bVal);
        return sort.direction === "asc" ? cmp : -cmp;
      } else {
        const cmp = String(aVal).localeCompare(String(bVal));
        return sort.direction === "asc" ? cmp : -cmp;
      }
    });
  }, [filtered, sort]);

  // ── 可见列 ────────────────────────────────────────────────────────────────
  const displayColumns = useMemo(() => {
    if (!visibleColumns) return columns;
    return columns.filter((col) => visibleColumns.has(col.key));
  }, [columns, visibleColumns]);

  // ── 排序切换 ──────────────────────────────────────────────────────────────
  const handleSort = useCallback((key: string) => {
    setSort((prev) => {
      if (prev?.key !== key) return { key, direction: "asc" };
      if (prev.direction === "asc") return { key, direction: "desc" };
      return null;
    });
  }, []);

  // ── 全选切换 ──────────────────────────────────────────────────────────────
  const allIds = useMemo(() => new Set(sorted.map(keyExtractor)), [sorted, keyExtractor]);
  const allSelected = selectedIds && allIds.size > 0 &&
    [...allIds].every((id) => selectedIds.has(id));

  const handleSelectAll = useCallback(() => {
    if (!onSelectionChange || !selectedIds) return;
    if (allSelected) {
      onSelectionChange(new Set());
    } else {
      onSelectionChange(new Set(allIds));
    }
  }, [allSelected, allIds, onSelectionChange, selectedIds]);

  const handleSelectOne = useCallback(
    (id: string | number) => {
      if (!onSelectionChange || !selectedIds) return;
      const next = new Set(selectedIds);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      onSelectionChange(next);
    },
    [onSelectionChange, selectedIds],
  );

  // ── 列可见性切换 ──────────────────────────────────────────────────────────
  const toggleColumn = useCallback((key: string) => {
    setVisibleColumns((prev) => {
      const base = prev ?? new Set(columns.map((c) => c.key));
      const next = new Set(base);
      if (next.has(key)) {
        if (next.size > 1) next.delete(key); // 至少保留一列
      } else {
        next.add(key);
      }
      return next;
    });
  }, [columns]);

  // ── 骨架屏行 ──────────────────────────────────────────────────────────────
  const SkeletonRow = () => (
    <tr className="animate-pulse">
      {selectable && (
        <td className="px-4 py-3">
          <div className="size-4 rounded bg-black/[0.06] dark:bg-white/[0.06]" />
        </td>
      )}
      {displayColumns.map((col) => (
        <td key={col.key} className="px-4 py-3">
          <div className="h-4 rounded bg-black/[0.04] dark:bg-white/[0.04] w-3/4" />
        </td>
      ))}
    </tr>
  );

  const SortIcon = ({ columnKey }: { columnKey: string }) => {
    if (sort?.key !== columnKey) return <ArrowUpDown className="size-3 text-muted-foreground/40" />;
    return sort.direction === "asc" ? (
      <ArrowUp className="size-3 text-[var(--brand-accent)]" />
    ) : (
      <ArrowDown className="size-3 text-[var(--brand-accent)]" />
    );
  };

  const selectedCount = selectedIds?.size ?? 0;

  return (
    <div className={cn("space-y-3", className)} data-testid={testId}>
      {/* 工具栏：搜索 + 批量操作 + 列管理 */}
      {(searchable || selectable) && (
        <div className="flex items-center gap-3 flex-wrap">
          {/* 搜索 */}
          {searchable && (
            <div className="flex items-center gap-2 px-3 py-2 rounded-lg border border-black/[0.06] dark:border-white/[0.06] text-sm flex-1 min-w-[200px] max-w-sm" style={{ background: "var(--bg-surface)" }}>
              <Search className="size-4 text-muted-foreground shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={searchPlaceholder || t("common.search")}
                className="flex-1 bg-transparent outline-none text-sm placeholder:text-muted-foreground"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery("")}
                  className="text-muted-foreground hover:text-foreground p-0.5"
                >
                  <X className="size-3.5" />
                </button>
              )}
            </div>
          )}

          {/* 选中计数 + 批量操作占位 */}
          {selectable && selectedCount > 0 && (
            <motion.div
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              className="flex items-center gap-2 text-sm"
            >
              <span className="text-muted-foreground">
                已选 <strong className="text-foreground">{selectedCount}</strong> 项
              </span>
            </motion.div>
          )}

          {/* 列管理按钮 */}
          <div className="relative ml-auto">
            <button
              onClick={() => setShowColumnMenu(!showColumnMenu)}
              className={cn(
                "flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs text-muted-foreground hover:text-foreground transition-colors border border-black/[0.06] dark:border-white/[0.06]",
                showColumnMenu && "ring-2 ring-[var(--brand-accent)]/20",
              )}
              style={{ background: "var(--bg-surface)" }}
            >
              <Columns3 className="size-3.5" />
              列
            </button>
            {showColumnMenu && (
              <>
                <div className="fixed inset-0 z-10" onClick={() => setShowColumnMenu(false)} />
                <div className="absolute right-0 top-full mt-1 z-20 w-48 py-1.5 rounded-xl border border-black/[0.06] dark:border-white/[0.08]" style={{ background: "var(--bg-elevated)" }}>
                  {columns.map((col) => (
                    <label
                      key={col.key}
                      className="flex items-center gap-2 px-3.5 py-2 text-sm hover:bg-black/[0.03] dark:hover:bg-white/[0.04] cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={!visibleColumns || visibleColumns.has(col.key)}
                        onChange={() => toggleColumn(col.key)}
                        className="size-3.5 rounded accent-[var(--brand-accent)]"
                      />
                      {col.header}
                    </label>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* 表格 */}
      <div
        className={cn(
          "overflow-auto rounded-xl border border-black/[0.05] dark:border-white/[0.06]",
        )}
        style={{ ...(maxHeight ? { maxHeight } : {}), background: "var(--bg-surface)" }}
      >
        <table className="w-full text-sm data-table">
          <thead>
            <tr className="border-b border-black/[0.05] dark:border-white/[0.06] bg-black/[0.01] dark:bg-white/[0.02]">
              {/* 选择列 */}
              {selectable && (
                <th className="w-10 px-4 py-3 text-left">
                  <input
                    type="checkbox"
                    checked={allSelected && allIds.size > 0}
                    ref={(el) => {
                      if (el) el.indeterminate = selectedCount > 0 && !allSelected;
                    }}
                    onChange={handleSelectAll}
                    className="size-3.5 rounded accent-[var(--brand-accent)]"
                  />
                </th>
              )}
              {displayColumns.map((col) => (
                <th
                  key={col.key}
                  className={cn(
                    "px-4 py-3 text-left text-xs font-semibold text-muted-foreground uppercase tracking-wider select-none",
                    col.sortable !== false && "cursor-pointer hover:text-foreground transition-colors",
                    col.headerClassName,
                  )}
                  style={{
                    width: col.width,
                    minWidth: col.minWidth,
                  }}
                  onClick={() => {
                    if (col.sortable !== false) {
                      handleSort(col.sortKey || col.key);
                    }
                  }}
                >
                  <span className="inline-flex items-center gap-1.5">
                    {col.header}
                    {col.sortable !== false && <SortIcon columnKey={col.sortKey || col.key} />}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {/* 加载态 */}
            {loading && Array.from({ length: skeletonRows }).map((_, i) => <SkeletonRow key={i} />)}

            {/* 空数据 */}
            {!loading && sorted.length === 0 && (
              <tr>
                <td
                  colSpan={displayColumns.length + (selectable ? 1 : 0)}
                  className="px-4 py-16 text-center"
                >
                  <p className="text-sm font-medium text-muted-foreground">
                    {emptyMessage || t("common.noData")}
                  </p>
                  {emptyDescription && (
                    <p className="text-xs text-muted-foreground mt-1">{emptyDescription}</p>
                  )}
                </td>
              </tr>
            )}

            {/* 数据行 */}
            {!loading && !disableRowAnimation && (
              <AnimatePresence>
                {sorted.map((item, idx) => {
                  const id = keyExtractor(item);
                  const isSelected = selectedIds?.has(id);
                  return (
                    <motion.tr
                      key={id}
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ delay: Math.min(idx * 0.015, 0.3) }}
                      className={cn(
                        "border-b border-black/[0.03] dark:border-white/[0.03] transition-colors",
                        onRowClick && "cursor-pointer",
                        isSelected
                          ? "bg-[var(--brand-accent)]/[0.04]"
                          : "hover:bg-black/[0.02] dark:hover:bg-white/[0.02]",
                      )}
                      onClick={() => onRowClick?.(item)}
                    >
                      {selectable && (
                        <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            checked={isSelected ?? false}
                            onChange={() => handleSelectOne(id)}
                            className="size-3.5 rounded accent-[var(--brand-accent)]"
                          />
                        </td>
                      )}
                      {displayColumns.map((col) => (
                        <td
                          key={col.key}
                          className={cn("px-4 py-3", col.className)}
                          style={{ width: col.width, minWidth: col.minWidth }}
                        >
                          {col.render(item)}
                        </td>
                      ))}
                    </motion.tr>
                  );
                })}
              </AnimatePresence>
            )}

            {/* 数据行 — 无动画版本（大数据量） */}
            {!loading && disableRowAnimation &&
              sorted.map((item) => {
                const id = keyExtractor(item);
                const isSelected = selectedIds?.has(id);
                return (
                  <tr
                    key={id}
                    className={cn(
                      "border-b border-black/[0.03] dark:border-white/[0.03] transition-colors",
                      onRowClick && "cursor-pointer",
                      isSelected
                        ? "bg-[var(--brand-accent)]/[0.04]"
                        : "hover:bg-black/[0.02] dark:hover:bg-white/[0.02]",
                    )}
                    onClick={() => onRowClick?.(item)}
                  >
                    {selectable && (
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={isSelected ?? false}
                          onChange={() => handleSelectOne(id)}
                          className="size-3.5 rounded accent-[var(--brand-accent)]"
                        />
                      </td>
                    )}
                    {displayColumns.map((col) => (
                      <td
                        key={col.key}
                        className={cn("px-4 py-3", col.className)}
                        style={{ width: col.width, minWidth: col.minWidth }}
                      >
                        {col.render(item)}
                      </td>
                    ))}
                  </tr>
                );
              })
            }
          </tbody>
        </table>
      </div>

      {/* 底部：数据统计 */}
      {showFooterCount && (
        <div className="text-xs text-muted-foreground">
          {t("common.totalItems", { count: filtered.length })}
          {searchQuery && ` (${t("common.filtered")})`}
        </div>
      )}
    </div>
  );
}
