/**
 * API 辅助函数测试 — Token 管理、request URL 构造、API_BASE 计算。
 *
 * 覆盖 @/services/client.ts 中的非 ApiError 导出函数：
 *   - getToken / setTokens / clearTokens（HttpOnly Cookie 模式，noop）
 *   - request 函数（URL 拼接、查询参数处理）
 *   - API_BASE 默认值行为
 *
 * 注意：Token 现在通过 HttpOnly Cookie 自动携带，不再存储在 localStorage。
 */
import { describe, it, expect, vi, beforeEach } from "vitest";

import { getToken, setTokens, clearTokens } from "@/services/api";
import { request } from "@/services/client";

// ==================== Tests ====================

describe("Token 管理函数 (HttpOnly Cookie 模式)", () => {
  describe("getToken", () => {
    it("返回 null（Cookie 由浏览器管理，JS 不可读）", () => {
      expect(getToken()).toBeNull();
    });
  });

  describe("setTokens", () => {
    it("noop — Token 由服务端 Set-Cookie 自动设置", () => {
      expect(() => setTokens("any", "value")).not.toThrow();
    });
  });

  describe("clearTokens", () => {
    it("noop — Cookie 由 /auth/logout 服务端清除", () => {
      expect(() => clearTokens()).not.toThrow();
    });
  });
});

/* ==================== request 函数 — URL 构造与参数处理 ==================== */

/** 创建一个 mock fetch 并返回辅助函数 */
function mockFetchOk(data: unknown = { data: "ok" }) {
  const mockFn = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(data), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
  // 直接替换全局 fetch，避免 vi.spyOn 累积包装问题
  globalThis.fetch = mockFn;
  return {
    /** 提取最近一次 fetch 调用的完整 URL */
    lastUrl: (): string => mockFn.mock.calls[0]?.[0] as string,
    /** 提取最近一次 fetch 调用的 RequestInit */
    lastInit: (): RequestInit => mockFn.mock.calls[0]?.[1] as RequestInit,
  };
}

describe("request 函数 — URL 构造与参数处理", () => {
  let helpers: ReturnType<typeof mockFetchOk>;

  beforeEach(() => {
    helpers = mockFetchOk();
  });

  it("使用默认 API_BASE 拼接请求路径", async () => {
    await request("/overview");

    expect(helpers.lastUrl()).toBe("http://localhost:8000/api/v1/overview");
  });

  it("子路径正确拼接到 API_BASE", async () => {
    await request("/sessions/42");

    expect(helpers.lastUrl()).toBe("http://localhost:8000/api/v1/sessions/42");
  });

  it("将 params 中的键值对追加为查询参数", async () => {
    await request("/search", {
      params: { q: "hello", page: "1" },
    });

    const url = new URL(helpers.lastUrl());
    expect(url.searchParams.get("q")).toBe("hello");
    expect(url.searchParams.get("page")).toBe("1");
  });

  it("过滤 params 中值为 undefined 的键", async () => {
    await request("/search", {
      params: { q: "keyword", category: undefined, limit: undefined },
    });

    const url = new URL(helpers.lastUrl());
    expect(url.searchParams.get("q")).toBe("keyword");
    expect(url.searchParams.has("category")).toBe(false);
    expect(url.searchParams.has("limit")).toBe(false);
  });

  it("params 为 undefined 时不追加任何查询参数", async () => {
    await request("/clean", { params: undefined });

    expect(helpers.lastUrl()).toBe("http://localhost:8000/api/v1/clean");
  });

  it("params 为空对象时不追加查询参数", async () => {
    await request("/empty-params", { params: {} });

    expect(helpers.lastUrl()).toBe("http://localhost:8000/api/v1/empty-params");
  });

  it("查询参数值包含特殊字符时正确编码", async () => {
    await request("/search", {
      params: { q: "hello world & more", filter: "type=AI" },
    });

    const url = new URL(helpers.lastUrl());
    expect(url.searchParams.get("q")).toBe("hello world & more");
    expect(url.searchParams.get("filter")).toBe("type=AI");
    // URL 编码后不应包含原始特殊字符（空格 → +，& → %26，= → %3D）
    expect(url.toString()).not.toContain("hello world & more");
    expect(url.toString()).toContain("hello+world+%26+more");
    expect(url.toString()).toContain("type%3DAI");
  });

  it("同时有数字和字符串类型的参数值", async () => {
    await request("/items", {
      params: { limit: 10, offset: "5" },
    });

    const url = new URL(helpers.lastUrl());
    expect(url.searchParams.get("limit")).toBe("10");
    expect(url.searchParams.get("offset")).toBe("5");
  });

  it("GET 请求不发送 body", async () => {
    await request("/get-test", { method: "GET" });

    const init = helpers.lastInit();
    expect(init.method).toBe("GET");
    expect(init.body).toBeUndefined();
  });

  it("POST 请求包含 JSON body", async () => {
    const body = { name: "test", value: 42 };
    await request("/post-test", { method: "POST", body });

    const init = helpers.lastInit();
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual(body);
  });
});

/* ==================== API_BASE 计算 ==================== */

describe("API_BASE 计算", () => {
  let helpers: ReturnType<typeof mockFetchOk>;

  beforeEach(() => {
    helpers = mockFetchOk({});
  });

  it("默认 API_BASE 为 http://localhost:8000/api/v1（未设置 VITE_API_BASE_URL 时）", async () => {
    await request("/test");

    expect(helpers.lastUrl()).toBe("http://localhost:8000/api/v1/test");
  });

  it("API_BASE 不包含尾部斜杠，路径以 / 开头时正确拼接", async () => {
    await request("/projects/names");

    const url = helpers.lastUrl();
    // 不应出现双斜杠
    expect(url).not.toContain("//api");
    expect(url).toBe("http://localhost:8000/api/v1/projects/names");
  });

  it("生成的 URL 为有效的 http 协议 URL", async () => {
    await request("/health");

    const url = helpers.lastUrl();
    expect(() => new URL(url)).not.toThrow();
    expect(url).toMatch(/^https?:\/\//);
  });
});
