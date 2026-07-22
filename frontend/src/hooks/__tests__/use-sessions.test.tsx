import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

/* ==================== Mocks (hoisted by Vitest) ==================== */

const mockSessionsList = vi.fn();
const mockProjectNames = vi.fn();
const mockModelList = vi.fn();

vi.mock("@/services/api", () => ({
  sessionsApi: { list: (...args: unknown[]) => mockSessionsList(...args) },
  projectsApi: { names: (...args: unknown[]) => mockProjectNames(...args) },
  modelsApi: { list: (...args: unknown[]) => mockModelList(...args) },
}));

import { useSessions, useProjectNames, useModelNames } from "@/hooks/use-sessions";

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

describe("useSessions", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const defaultArgs: [string, string, string, string, number, number] = [
    "",
    "",
    "",
    "",
    0,
    20,
  ];

  it("返回 loading 状态（初始）", () => {
    mockSessionsList.mockReturnValue(new Promise(() => {}));
    const { result } = renderHook(
      () => useSessions(...defaultArgs),
      { wrapper: createWrapper() },
    );
    expect(result.current.isLoading).toBe(true);
    expect(result.current.data).toBeUndefined();
  });

  it("成功获取 sessions 数据", async () => {
    const mockData = [
      { id: 1, project: "my-project", model: "claude-sonnet-4-6", input_tokens: 1000, output_tokens: 500, cost: 0.05 },
      { id: 2, project: "my-project", model: "claude-opus-4-8", input_tokens: 200, output_tokens: 100, cost: 0.03 },
    ];
    mockSessionsList.mockResolvedValue(mockData);

    const { result } = renderHook(
      () => useSessions(...defaultArgs),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockSessionsList).toHaveBeenCalledTimes(1);
  });

  it("网络错误时返回 error 状态", async () => {
    mockSessionsList.mockRejectedValue(new Error("Network error"));
    const { result } = renderHook(
      () => useSessions(...defaultArgs),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeDefined();
  });

  it("传递正确的 pageSize 和 offset（page=0 时 offset=0）", async () => {
    mockSessionsList.mockResolvedValue([]);

    const { result } = renderHook(
      () => useSessions("", "", "", "", 0, 20),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockSessionsList).toHaveBeenCalledWith(
      expect.objectContaining({ limit: 20, offset: 0 }),
    );
  });

  it("传递正确的 pageSize 和 offset（page=2 时 offset=40）", async () => {
    mockSessionsList.mockResolvedValue([]);

    const { result } = renderHook(
      () => useSessions("", "", "", "", 2, 20),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockSessionsList).toHaveBeenCalledWith(
      expect.objectContaining({ limit: 20, offset: 40 }),
    );
  });

  it("将过滤参数（project、model、日期）传递给 API", async () => {
    mockSessionsList.mockResolvedValue([]);

    const { result } = renderHook(
      () => useSessions("my-project", "opus", "2026-06-01", "2026-06-30", 0, 20),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockSessionsList).toHaveBeenCalledWith({
      project: "my-project",
      model: "opus",
      start_date: "2026-06-01",
      end_date: "2026-06-30",
      limit: 20,
      offset: 0,
    });
  });

  it("空字符串参数转换为 undefined", async () => {
    mockSessionsList.mockResolvedValue([]);

    const { result } = renderHook(
      () => useSessions("", "", "", "", 0, 20),
      { wrapper: createWrapper() },
    );
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(mockSessionsList).toHaveBeenCalledWith({
      project: undefined,
      model: undefined,
      start_date: undefined,
      end_date: undefined,
      limit: 20,
      offset: 0,
    });
  });
});

describe("useProjectNames", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取项目名称列表", async () => {
    const mockData = ["project-alpha", "project-beta", "project-gamma"];
    mockProjectNames.mockResolvedValue(mockData);

    const { result } = renderHook(() => useProjectNames(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockProjectNames).toHaveBeenCalledTimes(1);
  });
});

describe("useModelNames", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("成功获取模型名称列表", async () => {
    const mockData = [
      { id: 1, name: "claude-sonnet-4-6", provider: "anthropic" },
      { id: 2, name: "claude-opus-4-8", provider: "anthropic" },
    ];
    mockModelList.mockResolvedValue(mockData);

    const { result } = renderHook(() => useModelNames(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data).toEqual(mockData);
    expect(mockModelList).toHaveBeenCalledTimes(1);
  });
});
