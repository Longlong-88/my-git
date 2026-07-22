/** API 调用 → React Query 状态更新 → UI 渲染 全链路集成测试
 *
 *  验证前端数据流的四个关键环节：
 *  1. 组件挂载触发 API 调用
 *  2. React Query 管理加载/成功/错误状态
 *  3. 状态变化驱动条件渲染（loading / error / empty / data）
 *  4. 参数变化触发重新请求
 *
 *  架构：@/services/api (mocked) → useQuery hook → 测试组件 → DOM 断言
 */

import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, renderHook } from "@testing-library/react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";

/* ==================== Mock 设置 ==================== */

/** 模拟概览 API */
const mockOverviewGet = vi.fn();
/** 模拟模型分布 API */
const mockModelDistribution = vi.fn();
/** 模拟 Sessions 列表 API */
const mockSessionsList = vi.fn();
/** 模拟项目名称 API */
const mockProjectNames = vi.fn();

vi.mock("@/services/api", () => ({
  overviewApi: {
    get: (...args: unknown[]) => mockOverviewGet(...args),
  },
  modelsApi: {
    distribution: (...args: unknown[]) => mockModelDistribution(...args),
  },
  sessionsApi: {
    list: (...args: unknown[]) => mockSessionsList(...args),
  },
  projectsApi: {
    names: (...args: unknown[]) => mockProjectNames(...args),
  },
}));

/* ==================== 测试辅助工具 ==================== */

/** 创建 QueryClientWrapper — 所有渲染必须包裹此 Provider。
 *
 *  retry: false 确保测试中不会自动重试，便于断言 error 状态。
 */
function createWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };
}

/* ==================== 测试组件 ==================== */

/** 模拟概览页面组件 — 同时请求概览数据和模型分布。
 *
 *  展示完整的状态转换：loading → data / error / empty
 */
function OverviewPage() {
  const overview = useQuery({
    queryKey: ["overview"],
    queryFn: () => mockOverviewGet(),
  });
  const distribution = useQuery({
    queryKey: ["modelDistribution"],
    queryFn: () => mockModelDistribution(),
  });

  // 任一查询在加载中
  if (overview.isLoading || distribution.isLoading) {
    return (
      <div data-testid="page-loading">
        <span data-testid="loading-spinner">加载中...</span>
      </div>
    );
  }

  // 任一查询出错
  if (overview.isError || distribution.isError) {
    const errorMsg =
      overview.isError && overview.error instanceof Error
        ? overview.error.message
        : distribution.isError && distribution.error instanceof Error
          ? distribution.error.message
          : "未知错误";
    return (
      <div data-testid="page-error">
        <span data-testid="error-message">错误: {errorMsg}</span>
      </div>
    );
  }

  // 数据为空
  if (!overview.data && !distribution.data) {
    return <div data-testid="page-empty">暂无数据</div>;
  }

  return (
    <div data-testid="page-data">
      <h1 data-testid="overview-title">概览面板</h1>
      {overview.data && (
        <div data-testid="overview-cost">
          总成本: {(overview.data as { total_cost_rmb: number }).total_cost_rmb}
        </div>
      )}
      {distribution.data && (
        <div data-testid="distribution-models">
          {JSON.stringify(distribution.data)}
        </div>
      )}
    </div>
  );
}

/** 模拟 Sessions 过滤列表组件 — 接受 filter 参数，验证参数变化时重新请求。
 *
 *  @param filter - 项目过滤关键词，变化时触发新的 query
 */
function SessionsList({ filter }: { filter: string }) {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["sessions", filter],
    queryFn: () => mockSessionsList({ project: filter }),
  });

  if (isLoading) return <div data-testid="sessions-loading">加载会话中...</div>;
  if (isError)
    return (
      <div data-testid="sessions-error">
        错误: {(error as Error).message}
      </div>
    );
  if (!data || (Array.isArray(data) && data.length === 0)) {
    return <div data-testid="sessions-empty">暂无会话记录</div>;
  }
  return (
    <div data-testid="sessions-data">
      共 {Array.isArray(data) ? data.length : 0} 条记录
    </div>
  );
}

/** 多查询并发组件 — 同时发起多个独立查询，验证互不干扰。
 *
 *  模拟仪表盘场景：同时获取概览、模型分布、项目名称。
 */
function MultiQueryDashboard() {
  const overview = useQuery({
    queryKey: ["concurrent", "overview"],
    queryFn: () => mockOverviewGet(),
  });
  const distribution = useQuery({
    queryKey: ["concurrent", "modelDistribution"],
    queryFn: () => mockModelDistribution(),
  });
  const projects = useQuery({
    queryKey: ["concurrent", "projectNames"],
    queryFn: () => mockProjectNames(),
  });

  return (
    <div>
      <div data-testid="concurrent-overview">
        {overview.isLoading
          ? "loading"
          : overview.isError
            ? "error"
            : JSON.stringify(overview.data)}
      </div>
      <div data-testid="concurrent-distribution">
        {distribution.isLoading
          ? "loading"
          : distribution.isError
            ? "error"
            : JSON.stringify(distribution.data)}
      </div>
      <div data-testid="concurrent-projects">
        {projects.isLoading
          ? "loading"
          : projects.isError
            ? "error"
            : JSON.stringify(projects.data)}
      </div>
    </div>
  );
}

/** 空数据处理组件 — 专门测试各种空数据边界情况。
 *
 *  @param scenario - 控制返回何种空值：empty-array | null | undefined
 */
function EmptyStateTester({ scenario }: { scenario: string }) {
  const { data, isLoading } = useQuery({
    queryKey: ["emptyTest", scenario],
    queryFn: () => {
      switch (scenario) {
        case "empty-array":
          return Promise.resolve([]);
        case "null":
          return Promise.resolve(null);
        case "undefined":
          return Promise.resolve(undefined);
        default:
          return Promise.resolve([]);
      }
    },
  });

  if (isLoading) return <div data-testid="empty-loading">加载中...</div>;
  if (!data || (Array.isArray(data) && data.length === 0)) {
    return (
      <div data-testid="empty-state">
        暂无数据 — 场景: {scenario}
      </div>
    );
  }
  return <div data-testid="has-data">{JSON.stringify(data)}</div>;
}

/* ==================== 测试套件 ==================== */

describe("API 调用 → 状态更新 → UI 渲染 全链路集成测试", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  /* ---------- 1. 数据加载 → 渲染流程 ---------- */

  describe("数据加载 → 渲染流程", () => {
    it("初始渲染显示 loading 状态", () => {
      // 模拟永不 resolve 的 Promise，保持 loading 状态
      mockOverviewGet.mockReturnValue(new Promise(() => {}));
      mockModelDistribution.mockReturnValue(new Promise(() => {}));

      render(<OverviewPage />, { wrapper: createWrapper() });

      expect(screen.getByTestId("page-loading")).toBeDefined();
      expect(screen.getByTestId("loading-spinner")).toBeDefined();
    });

    it("API 成功后渲染数据内容", async () => {
      mockOverviewGet.mockResolvedValue({ total_cost_rmb: 123.456 });
      mockModelDistribution.mockResolvedValue([
        { model: "claude-sonnet-4-6", count: 30 },
      ]);

      render(<OverviewPage />, { wrapper: createWrapper() });

      // 断言 loading 先出现
      expect(screen.getByTestId("page-loading")).toBeDefined();

      // 等待数据渲染
      await waitFor(() => {
        expect(screen.getByTestId("page-data")).toBeDefined();
      });

      // 验证数据内容正确渲染
      expect(screen.getByTestId("overview-title")).toBeDefined();
      expect(screen.getByTestId("overview-cost")).toBeDefined();
      expect(screen.getByTestId("distribution-models")).toBeDefined();

      // 验证 API 被正确调用
      expect(mockOverviewGet).toHaveBeenCalledTimes(1);
      expect(mockModelDistribution).toHaveBeenCalledTimes(1);
    });

    it("hook 的 renderHook 也能验证数据加载流程", async () => {
      const mockData = {
        total_cost_rmb: 999.99,
        total_sessions: 100,
        total_tokens: 5000000,
      };
      mockOverviewGet.mockResolvedValue(mockData);

      const { result } = renderHook(
        () =>
          useQuery({
            queryKey: ["overview"],
            queryFn: () => mockOverviewGet(),
          }),
        { wrapper: createWrapper() },
      );

      // 初始状态为 loading
      expect(result.current.isLoading).toBe(true);
      expect(result.current.data).toBeUndefined();

      // 等待加载完成
      await waitFor(() => {
        expect(result.current.isSuccess).toBe(true);
      });

      expect(result.current.data).toEqual(mockData);
    });
  });

  /* ---------- 2. API 错误 → 错误状态 ---------- */

  describe("API 错误 → 错误状态", () => {
    it("API 请求失败时显示错误信息", async () => {
      // 概览查询失败，模型分布查询正常完成 — 任一错误即显示错误页
      mockOverviewGet.mockRejectedValue(new Error("网络连接失败"));
      mockModelDistribution.mockResolvedValue([{ model: "sonnet", count: 10 }]);

      render(<OverviewPage />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("page-error")).toBeDefined();
      });

      expect(screen.getByText(/网络连接失败/)).toBeDefined();
    });

    it("第二个查询失败也能捕获错误", async () => {
      // 概览查询正常，模型分布查询失败
      mockOverviewGet.mockResolvedValue({ total_cost_rmb: 100 });
      mockModelDistribution.mockRejectedValue(new Error("模型数据获取失败"));

      render(<OverviewPage />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("page-error")).toBeDefined();
      });

      expect(screen.getByText(/模型数据获取失败/)).toBeDefined();
    });

    it("两个查询同时失败 — 显示第一个错误", async () => {
      mockOverviewGet.mockRejectedValue(new Error("概览接口 500"));
      mockModelDistribution.mockRejectedValue(new Error("分布接口超时"));

      render(<OverviewPage />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("page-error")).toBeDefined();
      });

      // 优先显示 overview 的错误（代码中先检查 overview）
      expect(screen.getByText(/概览接口 500/)).toBeDefined();
    });

    it("Sessions 列表 API 错误时显示错误状态", async () => {
      mockSessionsList.mockRejectedValue(new Error("权限不足"));

      render(<SessionsList filter="my-project" />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("sessions-error")).toBeDefined();
      });

      expect(screen.getByText(/权限不足/)).toBeDefined();
    });

    it("错误后不会自动重试（retry: false）", async () => {
      mockOverviewGet.mockRejectedValue(new Error("服务器错误"));
      mockModelDistribution.mockResolvedValue([{ model: "opus", count: 3 }]);

      render(<OverviewPage />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("page-error")).toBeDefined();
      });

      // retry: false 时 — 每个查询只调用一次
      expect(mockOverviewGet).toHaveBeenCalledTimes(1);
      expect(mockModelDistribution).toHaveBeenCalledTimes(1);
    });
  });

  /* ---------- 3. 空数据 → 空状态 ---------- */

  describe("空数据 → 空状态", () => {
    it("两个查询都返回空值时显示空状态", async () => {
      mockOverviewGet.mockResolvedValue(null);
      mockModelDistribution.mockResolvedValue(null);

      render(<OverviewPage />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("page-empty")).toBeDefined();
      });

      expect(screen.getByText("暂无数据")).toBeDefined();
    });

    it("Sessions 返回空数组时显示空状态", async () => {
      mockSessionsList.mockResolvedValue([]);

      render(<SessionsList filter="empty-project" />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("sessions-empty")).toBeDefined();
      });

      expect(screen.getByText("暂无会话记录")).toBeDefined();
    });

    it("空数组场景 — 明确返回 []", async () => {
      render(<EmptyStateTester scenario="empty-array" />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("empty-state")).toBeDefined();
      });

      expect(screen.getByText(/场景: empty-array/)).toBeDefined();
    });

    it("null 响应数据视为空状态", async () => {
      render(<EmptyStateTester scenario="null" />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("empty-state")).toBeDefined();
      });

      expect(screen.getByText(/场景: null/)).toBeDefined();
    });

    it("undefined 响应数据视为空状态", async () => {
      render(<EmptyStateTester scenario="undefined" />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("empty-state")).toBeDefined();
      });

      expect(screen.getByText(/场景: undefined/)).toBeDefined();
    });
  });

  /* ---------- 4. 参数变化 → 重新请求 ---------- */

  describe("参数变化 → 重新请求", () => {
    it("filter 参数变化时 API 重新调用且携带新参数", async () => {
      mockSessionsList.mockResolvedValue([{ id: 1, project: "alpha" }]);

      const { rerender } = render(
        <SessionsList filter="project-alpha" />,
        { wrapper: createWrapper() },
      );

      // 等待首次请求完成
      await waitFor(() => {
        expect(screen.getByTestId("sessions-data")).toBeDefined();
      });

      expect(mockSessionsList).toHaveBeenCalledWith({ project: "project-alpha" });
      expect(mockSessionsList).toHaveBeenCalledTimes(1);

      // 更新 filter 参数
      mockSessionsList.mockResolvedValue([{ id: 2, project: "beta" }]);
      rerender(<SessionsList filter="project-beta" />);

      await waitFor(() => {
        expect(mockSessionsList).toHaveBeenCalledWith({ project: "project-beta" });
      });

      expect(mockSessionsList).toHaveBeenCalledTimes(2);
    });

    it("相同参数不触发重复请求（React Query 缓存命中）", async () => {
      mockSessionsList.mockResolvedValue([{ id: 1, project: "alpha" }]);

      const { rerender } = render(
        <SessionsList filter="same-project" />,
        { wrapper: createWrapper() },
      );

      await waitFor(() => {
        expect(screen.getByTestId("sessions-data")).toBeDefined();
      });

      expect(mockSessionsList).toHaveBeenCalledTimes(1);

      // 使用相同的 filter 重新渲染 — 不应再次请求
      rerender(<SessionsList filter="same-project" />);

      // 短暂等待，确认没有额外调用
      await new Promise((resolve) => setTimeout(resolve, 100));
      expect(mockSessionsList).toHaveBeenCalledTimes(1);
    });
  });

  /* ---------- 5. 并发请求 ---------- */

  describe("并发请求互不干扰", () => {
    it("三个独立查询同时发起且各自返回正确数据", async () => {
      mockOverviewGet.mockResolvedValue({ total_cost_rmb: 500 });
      mockModelDistribution.mockResolvedValue([
        { model: "opus", count: 5 },
      ]);
      mockProjectNames.mockResolvedValue(["project-a", "project-b"]);

      render(<MultiQueryDashboard />, { wrapper: createWrapper() });

      // 所有查询并发执行
      await waitFor(() => {
        const overviewEl = screen.getByTestId("concurrent-overview");
        expect(overviewEl.textContent).not.toBe("loading");
      });

      await waitFor(() => {
        const distributionEl = screen.getByTestId("concurrent-distribution");
        expect(distributionEl.textContent).not.toBe("loading");
      });

      await waitFor(() => {
        const projectsEl = screen.getByTestId("concurrent-projects");
        expect(projectsEl.textContent).not.toBe("loading");
      });

      // 三个 API 都被调用了
      expect(mockOverviewGet).toHaveBeenCalledTimes(1);
      expect(mockModelDistribution).toHaveBeenCalledTimes(1);
      expect(mockProjectNames).toHaveBeenCalledTimes(1);

      // 验证数据正确渲染
      expect(screen.getByTestId("concurrent-overview").textContent).toContain(
        "500",
      );
      expect(
        screen.getByTestId("concurrent-distribution").textContent,
      ).toContain("opus");
      expect(screen.getByTestId("concurrent-projects").textContent).toContain(
        "project-a",
      );
    });

    it("一个查询失败不影响其他查询正常渲染", async () => {
      mockOverviewGet.mockRejectedValue(new Error("概览加载失败"));
      mockModelDistribution.mockResolvedValue([
        { model: "sonnet", count: 20 },
      ]);
      mockProjectNames.mockResolvedValue(["single-project"]);

      render(<MultiQueryDashboard />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("concurrent-overview").textContent).toBe(
          "error",
        );
      });

      // 其他两个查询正常渲染
      await waitFor(() => {
        const distEl = screen.getByTestId("concurrent-distribution");
        expect(distEl.textContent).toContain("sonnet");
      });

      await waitFor(() => {
        const projEl = screen.getByTestId("concurrent-projects");
        expect(projEl.textContent).toContain("single-project");
      });

      // 三个 API 都被调用了（失败的也被调用了一次）
      expect(mockOverviewGet).toHaveBeenCalledTimes(1);
      expect(mockModelDistribution).toHaveBeenCalledTimes(1);
      expect(mockProjectNames).toHaveBeenCalledTimes(1);
    });

    it("部分查询慢速返回时其他查询数据先行展示", async () => {
      // 概览和项目名称快速返回
      mockOverviewGet.mockResolvedValue({ total_cost_rmb: 100 });
      mockProjectNames.mockResolvedValue(["fast-project"]);

      // 模型分布延迟返回
      let resolveDistribution: (value: unknown) => void;
      const distributionPromise = new Promise((resolve) => {
        resolveDistribution = resolve;
      });
      mockModelDistribution.mockReturnValue(distributionPromise);

      render(<MultiQueryDashboard />, { wrapper: createWrapper() });

      // 快速查询已完成
      await waitFor(() => {
        expect(screen.getByTestId("concurrent-overview").textContent).toContain(
          "100",
        );
      });

      await waitFor(() => {
        expect(
          screen.getByTestId("concurrent-projects").textContent,
        ).toContain("fast-project");
      });

      // 慢速查询仍在 loading
      expect(
        screen.getByTestId("concurrent-distribution").textContent,
      ).toBe("loading");

      // 慢速查询完成
      resolveDistribution!([{ model: "haiku", count: 10 }]);

      await waitFor(() => {
        expect(
          screen.getByTestId("concurrent-distribution").textContent,
        ).toContain("haiku");
      });
    });
  });

  /* ---------- 6. QueryClient 缓存行为 ---------- */

  describe("React Query 缓存行为", () => {
    it("相同 queryKey 的多个组件共享缓存 — 只请求一次", async () => {
      mockOverviewGet.mockResolvedValue({ total_cost_rmb: 300 });

      // 两个独立组件使用相同的 queryKey
      function ComponentA() {
        const { data, isLoading } = useQuery({
          queryKey: ["shared-cache"],
          queryFn: () => mockOverviewGet(),
        });
        if (isLoading) return <div data-testid="comp-a-loading">A loading</div>;
        return (
          <div data-testid="comp-a-data">
            A: {(data as { total_cost_rmb: number }).total_cost_rmb}
          </div>
        );
      }

      function ComponentB() {
        const { data, isLoading } = useQuery({
          queryKey: ["shared-cache"],
          queryFn: () => mockOverviewGet(),
        });
        if (isLoading) return <div data-testid="comp-b-loading">B loading</div>;
        return (
          <div data-testid="comp-b-data">
            B: {(data as { total_cost_rmb: number }).total_cost_rmb}
          </div>
        );
      }

      function Parent() {
        return (
          <div>
            <ComponentA />
            <ComponentB />
          </div>
        );
      }

      render(<Parent />, { wrapper: createWrapper() });

      await waitFor(() => {
        expect(screen.getByTestId("comp-a-data")).toBeDefined();
      });
      await waitFor(() => {
        expect(screen.getByTestId("comp-b-data")).toBeDefined();
      });

      // mock 只被调用一次 — 缓存生效
      expect(mockOverviewGet).toHaveBeenCalledTimes(1);

      // 两个组件都拿到了数据
      expect(screen.getByTestId("comp-a-data").textContent).toContain("300");
      expect(screen.getByTestId("comp-b-data").textContent).toContain("300");
    });
  });
});
