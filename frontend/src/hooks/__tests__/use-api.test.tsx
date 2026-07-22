import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

/* ==================== Mocks（由 Vitest 提升到顶层） ==================== */

const mockAlertsList = vi.fn();
const mockBudgetsList = vi.fn();
const mockProjectNames = vi.fn();
const mockProjectsList = vi.fn();
const mockOptimizationRules = vi.fn();
const mockRuleTemplates = vi.fn();
const mockOptimizationLog = vi.fn();
const mockSavingsByType = vi.fn();
const mockAutoApplySummary = vi.fn();
const mockAutoApplyCandidates = vi.fn();
const mockRecommendations = vi.fn();
const mockSavingsSummary = vi.fn();
const mockAnalysisSavingsTrend = vi.fn();
const mockCostTrend = vi.fn();
const mockMonthlyProjection = vi.fn();

vi.mock("@/services/api", () => ({
  alertsApi: {
    list: (...args: unknown[]) => mockAlertsList(...args),
  },
  budgetsApi: {
    list: (...args: unknown[]) => mockBudgetsList(...args),
  },
  projectsApi: {
    names: (...args: unknown[]) => mockProjectNames(...args),
    list: (...args: unknown[]) => mockProjectsList(...args),
  },
  optimizationApi: {
    rules: (...args: unknown[]) => mockOptimizationRules(...args),
    templates: (...args: unknown[]) => mockRuleTemplates(...args),
    log: (...args: unknown[]) => mockOptimizationLog(...args),
    savingsByType: (...args: unknown[]) => mockSavingsByType(...args),
    autoApplySummary: (...args: unknown[]) => mockAutoApplySummary(...args),
    autoApplyCandidates: (...args: unknown[]) => mockAutoApplyCandidates(...args),
  },
  analysisApi: {
    recommendations: (...args: unknown[]) => mockRecommendations(...args),
    savingsSummary: (...args: unknown[]) => mockSavingsSummary(...args),
    savingsTrend: (...args: unknown[]) => mockAnalysisSavingsTrend(...args),
    costTrend: (...args: unknown[]) => mockCostTrend(...args),
    monthlyProjection: (...args: unknown[]) => mockMonthlyProjection(...args),
  },
}));

vi.mock("@/lib/date-constants", () => ({
  DATE_RANGES: {
    dashboard: 30,
    trends: 30,
    analysis: 30,
    forecast: 30,
    anomalyWindow: 30,
  },
}));

/* ==================== 导入（必须在 mock 之后） ==================== */

import { useAlerts } from "@/hooks/use-alerts";
import { useBudgetsList, useBudgetProjectNames } from "@/hooks/use-budgets";
import {
  useOptimizationRules,
  useRuleTemplates,
  useOptimizationLog,
  useSavingsByType,
  useAutoApplySummary,
  useAutoApplyCandidates,
} from "@/hooks/use-optimization";
import {
  useRecommendations,
  useSavingsSummary,
  useSavingsTrend,
  useCostTrend,
  useMonthlyProjection,
} from "@/hooks/use-analysis";
import { useProjects } from "@/hooks/use-projects";

/* ==================== 辅助函数 ==================== */

function createWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };
}

/* ==================== useAlerts ==================== */

describe("useAlerts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("初始时返回 loading 状态", () => {
    mockAlertsList.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(() => useAlerts(), { wrapper: createWrapper() });
    expect(result.current.isLoading).toBe(true);
    expect(result.current.data).toBeUndefined();
  });

  it("成功获取告警数据", async () => {
    const mockData = [
      {
        id: 1,
        budget_id: 1,
        alert_level: "warning",
        message: "预算使用率达到 80%",
        created_at: "2026-06-20T10:00:00Z",
        is_read: false,
      },
      {
        id: 2,
        budget_id: 1,
        alert_level: "critical",
        message: "预算使用率达到 100%",
        created_at: "2026-06-21T14:00:00Z",
        is_read: false,
      },
    ];
    mockAlertsList.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAlerts(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockAlertsList).toHaveBeenCalledTimes(1);
  });

  it("无参数时传递 undefined 给 API", async () => {
    mockAlertsList.mockResolvedValue([]);
    const { result } = renderHook(() => useAlerts(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockAlertsList).toHaveBeenCalledWith({
      budget_id: undefined,
      alert_level: undefined,
      limit: 100,
    });
  });

  it("传递 budgetId 时正确转换为数字", async () => {
    mockAlertsList.mockResolvedValue([]);
    renderHook(() => useAlerts("42"), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAlertsList).toHaveBeenCalled());

    expect(mockAlertsList).toHaveBeenCalledWith({
      budget_id: 42,
      alert_level: undefined,
      limit: 100,
    });
  });

  it("传递 alertLevel 时正确过滤", async () => {
    mockAlertsList.mockResolvedValue([]);
    renderHook(() => useAlerts(undefined, "critical"), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAlertsList).toHaveBeenCalled());

    expect(mockAlertsList).toHaveBeenCalledWith({
      budget_id: undefined,
      alert_level: "critical",
      limit: 100,
    });
  });

  it("同时传递 budgetId 和 alertLevel", async () => {
    mockAlertsList.mockResolvedValue([]);
    renderHook(() => useAlerts("10", "warning"), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAlertsList).toHaveBeenCalled());

    expect(mockAlertsList).toHaveBeenCalledWith({
      budget_id: 10,
      alert_level: "warning",
      limit: 100,
    });
  });

  it("网络错误时返回 error 状态", async () => {
    mockAlertsList.mockRejectedValue(new Error("网络连接失败"));
    const { result } = renderHook(() => useAlerts(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeDefined();
  });
});

/* ==================== useBudgetsList ==================== */

describe("useBudgetsList", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取预算列表", async () => {
    const mockData = [
      {
        id: 1,
        name: "全局预算",
        project_name: null,
        monthly_limit_rmb: 1000,
        warning_pct: 80,
        critical_pct: 100,
        current_spend_rmb: 450,
        period_start: "2026-06-01",
        period_end: "2026-06-30",
        enabled: true,
        notification_channels: "slack,email",
        last_alerted_at: null,
        last_alert_level: null,
        spend_pct: 45,
        status: "ok",
      },
      {
        id: 2,
        name: "研发项目预算",
        project_name: "dev-project",
        monthly_limit_rmb: 500,
        warning_pct: 80,
        critical_pct: 100,
        current_spend_rmb: 480,
        period_start: "2026-06-01",
        period_end: "2026-06-30",
        enabled: true,
        notification_channels: "console",
        last_alerted_at: "2026-06-22T10:00:00Z",
        last_alert_level: "warning",
        spend_pct: 96,
        status: "warning",
      },
    ];
    mockBudgetsList.mockResolvedValue(mockData);

    const { result } = renderHook(() => useBudgetsList(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockBudgetsList).toHaveBeenCalledTimes(1);
  });

  it("网络错误时返回 error 状态", async () => {
    mockBudgetsList.mockRejectedValue(new Error("服务不可用"));
    const { result } = renderHook(() => useBudgetsList(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeDefined();
  });

  it("初始时返回 loading 状态", () => {
    mockBudgetsList.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(() => useBudgetsList(), { wrapper: createWrapper() });
    expect(result.current.isLoading).toBe(true);
  });
});

/* ==================== useBudgetProjectNames ==================== */

describe("useBudgetProjectNames", () => {
  it("成功获取项目名称列表", async () => {
    const mockData = ["project-alpha", "project-beta", "project-gamma"];
    mockProjectNames.mockResolvedValue(mockData);

    const { result } = renderHook(() => useBudgetProjectNames(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockProjectNames).toHaveBeenCalledTimes(1);
  });
});

/* ==================== useProjects ==================== */

describe("useProjects", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取项目列表", async () => {
    const mockData = [
      { name: "dev-project", description: "开发项目", total_cost: 123.45 },
      { name: "research-project", description: "研究项目", total_cost: 67.89 },
    ];
    mockProjectsList.mockResolvedValue(mockData);

    const { result } = renderHook(() => useProjects(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
  });

  it("网络错误时返回 error 状态", async () => {
    mockProjectsList.mockRejectedValue(new Error("请求超时"));
    const { result } = renderHook(() => useProjects(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

/* ==================== useOptimizationRules ==================== */

describe("useOptimizationRules", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取优化规则列表", async () => {
    const mockData = [
      {
        id: 1,
        name: "Cache 优化",
        description: "启用 prompt caching 以降低重复成本",
        enabled: true,
        savings_pct: 15,
        is_seed: true,
      },
      {
        id: 9,
        name: "自定义规则 - 低复杂度路由",
        description: "对低复杂度请求自动路由到便宜的模型",
        enabled: true,
        savings_pct: 30,
        is_seed: false,
      },
    ];
    mockOptimizationRules.mockResolvedValue(mockData);

    const { result } = renderHook(() => useOptimizationRules(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockOptimizationRules).toHaveBeenCalledTimes(1);
  });

  it("API 返回空数组时正常处理", async () => {
    mockOptimizationRules.mockResolvedValue([]);

    const { result } = renderHook(() => useOptimizationRules(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual([]);
  });

  it("网络错误时返回 error 状态", async () => {
    mockOptimizationRules.mockRejectedValue(new Error("获取规则失败"));
    const { result } = renderHook(() => useOptimizationRules(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

/* ==================== useSavingsByType ==================== */

describe("useSavingsByType", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取按类型分组的节省数据", async () => {
    const mockData = [
      { type: "cache", total_savings: 150.5, count: 200 },
      { type: "model_routing", total_savings: 80.25, count: 45 },
      { type: "prompt_optimization", total_savings: 30.0, count: 67 },
    ];
    mockSavingsByType.mockResolvedValue(mockData);

    const { result } = renderHook(() => useSavingsByType(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockSavingsByType).toHaveBeenCalledTimes(1);
  });

  it("初始时返回 loading 状态", () => {
    mockSavingsByType.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(() => useSavingsByType(), { wrapper: createWrapper() });
    expect(result.current.isLoading).toBe(true);
  });
});

/* ==================== useRuleTemplates ==================== */

describe("useRuleTemplates", () => {
  it("成功获取规则模板列表", async () => {
    const mockData = [
      { name: "Cache 模板", description: "模板描述", sql: "SELECT 1" },
      { name: "路由模板", description: "路由模板描述", sql: "SELECT 2" },
    ];
    mockRuleTemplates.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRuleTemplates(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
  });
});

/* ==================== useOptimizationLog ==================== */

describe("useOptimizationLog", () => {
  it("成功获取优化日志（默认 limit=50）", async () => {
    const mockData = [
      {
        id: 1,
        rule_name: "Cache 优化",
        savings: 5.0,
        applied_at: "2026-06-22T10:00:00Z",
        status: "applied",
      },
    ];
    mockOptimizationLog.mockResolvedValue(mockData);

    const { result } = renderHook(() => useOptimizationLog(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockOptimizationLog).toHaveBeenCalledWith(50);
  });
});

/* ==================== useAutoApplySummary ==================== */

describe("useAutoApplySummary", () => {
  it("成功获取自动应用摘要", async () => {
    const mockData = {
      total_candidates: 12,
      auto_applied: 8,
      pending_review: 4,
      total_savings_rmb: 95.5,
    };
    mockAutoApplySummary.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAutoApplySummary(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
  });
});

/* ==================== useAutoApplyCandidates ==================== */

describe("useAutoApplyCandidates", () => {
  it("成功获取自动应用候选（默认 threshold=0.5）", async () => {
    const mockData = [
      { rule_id: 1, savings_estimate: 20, confidence: 0.85 },
      { rule_id: 2, savings_estimate: 15, confidence: 0.6 },
    ];
    mockAutoApplyCandidates.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAutoApplyCandidates(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockAutoApplyCandidates).toHaveBeenCalledWith(0.5);
  });
});

/* ==================== useRecommendations ==================== */

describe("useRecommendations", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取推荐列表", async () => {
    const mockData = [
      {
        id: 1,
        title: "启用 Prompt Caching",
        description: "当前缓存命中率为 0%，启用后可节省约 30% 成本",
        potential_savings: 150.0,
        category: "cache",
        priority: "high",
      },
      {
        id: 2,
        title: "优化模型选择",
        description: "对低复杂度请求使用更经济的模型",
        potential_savings: 80.0,
        category: "routing",
        priority: "medium",
      },
    ];
    mockRecommendations.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRecommendations(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockRecommendations).toHaveBeenCalledTimes(1);
  });

  it("初始时返回 loading 状态", () => {
    mockRecommendations.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(() => useRecommendations(), { wrapper: createWrapper() });
    expect(result.current.isLoading).toBe(true);
  });

  it("网络错误时返回 error 状态", async () => {
    mockRecommendations.mockRejectedValue(new Error("分析服务异常"));
    const { result } = renderHook(() => useRecommendations(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

/* ==================== useSavingsSummary ==================== */

describe("useSavingsSummary", () => {
  it("成功获取节省摘要", async () => {
    const mockData = {
      total_savings_rmb: 250.75,
      savings_rate: 0.18,
      monthly_avg_savings: 200.0,
      top_savings_category: "cache",
    };
    mockSavingsSummary.mockResolvedValue(mockData);

    const { result } = renderHook(() => useSavingsSummary(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
  });
});

/* ==================== useSavingsTrend ==================== */

describe("useSavingsTrend", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取节省趋势数据", async () => {
    const mockData = [
      { date: "2026-06-20", savings: 10.5, cumulative_savings: 200 },
      { date: "2026-06-21", savings: 8.0, cumulative_savings: 208 },
      { date: "2026-06-22", savings: 12.0, cumulative_savings: 220 },
    ];
    mockAnalysisSavingsTrend.mockResolvedValue(mockData);

    const { result } = renderHook(() => useSavingsTrend(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
  });

  it("不传 days 参数时使用默认值 30", async () => {
    mockAnalysisSavingsTrend.mockResolvedValue([]);
    renderHook(() => useSavingsTrend(), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAnalysisSavingsTrend).toHaveBeenCalled());

    expect(mockAnalysisSavingsTrend).toHaveBeenCalledWith(30);
  });

  it("传递自定义 days 参数时正确传递", async () => {
    mockAnalysisSavingsTrend.mockResolvedValue([]);
    renderHook(() => useSavingsTrend(7), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAnalysisSavingsTrend).toHaveBeenCalled());

    expect(mockAnalysisSavingsTrend).toHaveBeenCalledWith(7);
  });

  it("传递 days=0 时也正确传递（不替换为默认值）", async () => {
    mockAnalysisSavingsTrend.mockResolvedValue([]);
    renderHook(() => useSavingsTrend(0), { wrapper: createWrapper() });
    await waitFor(() => expect(mockAnalysisSavingsTrend).toHaveBeenCalled());

    // days=0 是 falsy，但 hooks 使用 ?? 运算，0 不会被默认值替换
    expect(mockAnalysisSavingsTrend).toHaveBeenCalledWith(0);
  });
});

/* ==================== useCostTrend ==================== */

describe("useCostTrend", () => {
  it("成功获取成本趋势数据（默认 30 天）", async () => {
    const mockData = {
      daily: [
        { date: "2026-06-20", cost: 25.0 },
        { date: "2026-06-21", cost: 30.0 },
      ],
    };
    mockCostTrend.mockResolvedValue(mockData);

    const { result } = renderHook(() => useCostTrend(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockCostTrend).toHaveBeenCalledWith(30);
  });

  it("传递自定义天数时正确使用", async () => {
    mockCostTrend.mockResolvedValue({ daily: [] });
    renderHook(() => useCostTrend(14), { wrapper: createWrapper() });
    await waitFor(() => expect(mockCostTrend).toHaveBeenCalled());

    expect(mockCostTrend).toHaveBeenCalledWith(14);
  });
});

/* ==================== useMonthlyProjection ==================== */

describe("useMonthlyProjection", () => {
  it("成功获取月度预测数据（默认 30 天）", async () => {
    const mockData = {
      projected_cost: 1200.0,
      confidence_interval: [1000, 1400],
      trend: "up",
    };
    mockMonthlyProjection.mockResolvedValue(mockData);

    const { result } = renderHook(() => useMonthlyProjection(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockMonthlyProjection).toHaveBeenCalledWith(30);
  });

  it("传递自定义 forecast 天数", async () => {
    mockMonthlyProjection.mockResolvedValue({ projected_cost: 800 });
    renderHook(() => useMonthlyProjection(60), { wrapper: createWrapper() });
    await waitFor(() => expect(mockMonthlyProjection).toHaveBeenCalled());

    expect(mockMonthlyProjection).toHaveBeenCalledWith(60);
  });
});
