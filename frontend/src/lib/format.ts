import i18n from "@/i18n";

/**
 * 获取当前语言的十万单位缩写
 */
function getTenThousandUnit(): string {
  return i18n.language?.startsWith("zh") ? "万" : "K";
}

/**
 * 金额格式化，根据当前语言选择货币符号。
 * 安全处理 null/undefined，返回 "-"。
 * 自动添加千分位分隔符。
 */
export function formatCurrency(value: number | null | undefined): string {
  if (value == null) return "-";
  const symbol = i18n.language?.startsWith("zh") ? "¥" : "$";

  // 根据金额大小选择小数位数
  let formatted: string;
  if (value >= 100) {
    // >=100：2位小数 + 千分位
    formatted = value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  } else if (value >= 1) {
    // 1-100：最多3位小数 + 千分位
    formatted = value.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 3 });
  } else {
    // <1：4位小数
    formatted = value.toLocaleString(undefined, { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  }

  return `${symbol}${formatted}`;
}

/**
 * Token 数量简写，根据语言环境使用对应单位。
 * 安全处理 null/undefined，返回 "-"。
 */
export function formatTokens(value: number | null | undefined): string {
  if (value == null) return "-";
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(1)}${getTenThousandUnit()}`;
  return value.toLocaleString();
}

/**
 * 百分比格式化：后端返回的值已是百分比（0-100 范围，如 38.15 表示 38.15%），
 * 直接格式化，不再乘以 100。
 * 安全处理 null/undefined，返回 "-"。
 */
export function formatPercentage(value: number | null | undefined): string {
  if (value == null) return "-";
  return `${value.toFixed(1)}%`;
}

/**
 * 通用数字简写，根据语言环境使用对应单位。
 * 安全处理 null/undefined，返回 "-"。
 */
export function formatNumber(value: number | null | undefined): string {
  if (value == null) return "-";
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(1)}${getTenThousandUnit()}`;
  if (value >= 1) return value.toFixed(2);
  return value.toFixed(4);
}

/**
 * 日期格式化：YYYY-MM-DD。
 * 安全处理 null/undefined，返回 "-"。
 */
export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "-";
  return dateStr.slice(0, 10);
}

/**
 * 时长格式化：分钟 → "59m" 或 "1h 59m"。
 * 安全处理 null/undefined，返回 "-"。
 */
export function formatDuration(minutes: number | null | undefined): string {
  if (minutes == null) return "-";
  if (minutes >= 60) {
    const h = Math.floor(minutes / 60);
    const m = Math.round(minutes % 60);
    return m > 0 ? `${h}h ${m}m` : `${h}h`;
  }
  return `${Math.round(minutes)}m`;
}

