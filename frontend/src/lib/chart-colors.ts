/**
 * 共享图表颜色系统 — 深色主题 v2.0
 *
 * 严格遵循 redesign-plan Section 6 图表配色规范：
 *   饼图/Donut: #0A84FF, #5AC8FA, #BF5AF2, #FF9F0A, #30D158, #FF453A, #FF375F, #64D2FF
 */

import { useMemo } from "react";

const DEEP_THEME_PALETTE = [
  "#0A84FF",
  "#5AC8FA",
  "#BF5AF2",
  "#FF9F0A",
  "#30D158",
  "#FF453A",
  "#FF375F",
  "#64D2FF",
] as const;

export const CHART_COLORS: readonly string[] = DEEP_THEME_PALETTE;
export const CHART_COLORS_5: readonly string[] = DEEP_THEME_PALETTE.slice(0, 5);

export function useChartColors(): string[] {
  return useMemo(() => [...DEEP_THEME_PALETTE], []);
}
