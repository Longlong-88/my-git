import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

/* ==================== Mocks (hoisted by Vitest) ==================== */

const mockOverviewGet = vi.fn();
const mockDailyTrends = vi.fn();
const mockDistribution = vi.fn();
const mockBudgetsList = vi.fn();

vi.mock("@/services/api", () => ({
  overviewApi: {
    get: (...args: unknown[]) => mockOverviewGet(...args),
    dailyTrends: (...args: unknown[]) => mockDailyTrends(...args),
  },
  modelsApi: {
    distribution: (...args: unknown[]) => mockDistribution(...args),
  },
  budgetsApi: {
    list: (...args: unknown[]) => mockBudgetsList(...args),
  },
}));

import { useOverview, useDailyTrends, useModelDistribution, useBudgets } from "@/hooks/use-dashboard";

/* ==================== Helpers ==================== */

function createWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };
}

/* ==================== Tests ==================== */

describe("useOverview", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("返回 loading 状态（初始）", () => {
    mockOverviewGet.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(() => useOverview(), { wrapper: createWrapper() });
    expect(result.current.isLoading).toBe(true);
    expect(result.current.data).toBeUndefined();
  });

  it("成功获取概览数据", async () => {
    const mockData = {
      total_cost_rmb: 123.456,
      total_sessions: 42,
      total_tokens: 1_000_000,
      avg_tokens_per_rmb: 8000,
      cache_hit_rate: 0.35,
    };
    mockOverviewGet.mockResolvedValue(mockData);

    const { result } = renderHook(() => useOverview(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockOverviewGet).toHaveBeenCalledTimes(1);
  });

  it("网络错误时返回 error 状态", async () => {
    mockOverviewGet.mockRejectedValue(new Error("Network error"));
    const { result } = renderHook(() => useOverview(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeDefined();
  });
});

describe("useModelDistribution", () => {
  it("成功获取模型分布数据", async () => {
    const mockData = [
      { model: "claude-opus-4-8", count: 10, total_cost: 50 },
      { model: "claude-sonnet-4-6", count: 30, total_cost: 80 },
    ];
    mockDistribution.mockResolvedValue(mockData);

    const { result } = renderHook(() => useModelDistribution(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useBudgets", () => {
  it("成功获取预算列表", async () => {
    const mockData = [{
      id: 1, name: "全局预算", project_name: null,
      monthly_limit_rmb: 100, warning_pct: 80, critical_pct: 100,
      current_spend_rmb: 45, period_start: "2026-06-01", period_end: "2026-06-30",
      enabled: true, notification_channels: "console",
      last_alerted_at: null, last_alert_level: null,
      spend_pct: 45, status: "ok",
    }];
    mockBudgetsList.mockResolvedValue(mockData);

    const { result } = renderHook(() => useBudgets(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useDailyTrends", () => {
  it("成功获取每日趋势数据（带日期范围）", async () => {
    const mockData = [{
      date: "2026-06-01", sessions: 5, input_tokens: 1000, output_tokens: 500,
      total_cost: 2.5, api_cost: 2.0, local_cost: 0.5, model: "opus",
      optimization_savings: 0, avg_tokens_per_session: 300,
    }];
    mockDailyTrends.mockResolvedValue(mockData);

    const { result } = renderHook(() => useDailyTrends(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockDailyTrends).toHaveBeenCalledWith(expect.any(String), expect.any(String));
  });
});
