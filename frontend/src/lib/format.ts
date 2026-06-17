import i18n from "@/i18n";

/**
 * 获取当前语言的十万单位缩写
 */
function getTenThousandUnit(): string {
  return i18n.language?.startsWith("zh") ? "万" : "K";
}

/**
 * 金额格式化，根据当前语言选择货币符号
 */
export function formatCurrency(value: number): string {
  const symbol = i18n.language?.startsWith("zh") ? "¥" : "$";
  if (value >= 100) return `${symbol}${value.toFixed(2)}`;
  if (value >= 1) return `${symbol}${value.toFixed(3)}`;
  return `${symbol}${value.toFixed(4)}`;
}

/**
 * Token 数量简写，根据语言环境使用对应单位
 */
export function formatTokens(value: number): string {
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(1)}${getTenThousandUnit()}`;
  return value.toLocaleString();
}

/**
 * 百分比格式化：XX.X%
 */
export function formatPercentage(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

/**
 * 通用数字简写，根据语言环境使用对应单位
 */
export function formatNumber(value: number): string {
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(1)}${getTenThousandUnit()}`;
  if (value >= 1) return value.toFixed(2);
  return value.toFixed(4);
}

/**
 * 日期格式化：YYYY-MM-DD
 */
export function formatDate(dateStr: string): string {
  return dateStr.slice(0, 10);
}
