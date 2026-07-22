import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * Table — 深色数据表格 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 表头: 11px, uppercase, var(--text-tertiary), font-medium, letter-spacing 0.04em
 * - 行高: 44px (h-11)
 * - 分隔线: 1px solid var(--divider)
 * - 斑马纹: 无（纯色行, hover 时整行高亮 bg-white/4）
 * - 单元格内边距: 12px 16px
 * - 数字列: right-aligned, tabular-nums
 */

const Table = React.forwardRef<HTMLTableElement, React.HTMLAttributes<HTMLTableElement>>(
  ({ className, ...props }, ref) => (
    <div className="w-full overflow-auto">
      <table ref={ref} className={cn("w-full caption-bottom", className)} {...props} />
    </div>
  ),
);
Table.displayName = "Table";

const TableHeader = React.forwardRef<HTMLTableSectionElement, React.HTMLAttributes<HTMLTableSectionElement>>(
  ({ className, ...props }, ref) => (
    <thead ref={ref} className={cn("border-b", className)} style={{ borderColor: "var(--divider)" }} {...props} />
  ),
);
TableHeader.displayName = "TableHeader";

const TableBody = React.forwardRef<HTMLTableSectionElement, React.HTMLAttributes<HTMLTableSectionElement>>(
  ({ className, ...props }, ref) => (
    <tbody ref={ref} className={cn(className)} {...props} />
  ),
);
TableBody.displayName = "TableBody";

const TableRow = React.forwardRef<HTMLTableRowElement, React.HTMLAttributes<HTMLTableRowElement>>(
  ({ className, ...props }, ref) => (
    <tr
      ref={ref}
      className={cn(
        "h-11 transition-colors",
        "hover:bg-white/4",
        className,
      )}
      style={{ borderBottom: "1px solid var(--divider)" }}
      {...props}
    />
  ),
);
TableRow.displayName = "TableRow";

const TableHead = React.forwardRef<HTMLTableCellElement, React.ThHTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...props }, ref) => (
    <th
      ref={ref}
      className={cn(
        "h-11 px-4 text-left align-middle",
        "text-[11px] font-medium uppercase tracking-[0.04em]",
        className,
      )}
      style={{ color: "var(--text-tertiary)" }}
      {...props}
    />
  ),
);
TableHead.displayName = "TableHead";

const TableCell = React.forwardRef<HTMLTableCellElement, React.TdHTMLAttributes<HTMLTableCellElement>>(
  ({ className, ...props }, ref) => (
    <td
      ref={ref}
      className={cn("px-4 align-middle h-11 text-[14px]", className)}
      style={{ color: "var(--text-primary)" }}
      {...props}
    />
  ),
);
TableCell.displayName = "TableCell";

export { Table, TableHeader, TableBody, TableRow, TableHead, TableCell };
