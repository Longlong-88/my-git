/** HTTP 客户端 — 请求封装、Token 管理、自动刷新、错误处理 */

/** 默认 API_BASE — 生产环境使用相对路径（经 Nginx 代理），开发环境直连 localhost */
const getDefaultApiBase = () => {
  if (import.meta.env.PROD) return "/api/v1";
  return "http://localhost:8000/api/v1";
};

const API_BASE = import.meta.env.VITE_API_BASE_URL || getDefaultApiBase();

/** 默认请求超时时间（毫秒） */
const DEFAULT_TIMEOUT = 30_000;

/* ==================== 自定义错误类 ==================== */

export class ApiError extends Error {
  public statusCode: number;
  public code: number;
  public detail: unknown;

  constructor(statusCode: number, code: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `HTTP ${statusCode}`);
    this.statusCode = statusCode;
    this.code = code;
    this.detail = detail;
  }

  get isAuthError() { return this.statusCode === 401; }
  get isForbidden() { return this.statusCode === 403; }
  get isNotFound() { return this.statusCode === 404; }
  get isValidationError() { return this.statusCode === 422; }
}

/* ==================== Token 管理 (HttpOnly Cookie) ==================== */

/** Token 现在通过 HttpOnly Cookie 自动携带，不再存储在 localStorage。
 *  以下函数保留接口兼容，内部不再操作 localStorage。
 */
function getToken(): string | null {
  // HttpOnly Cookie 由浏览器自动发送，JS 不可读取
  return null;
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars
function setTokens(access: string, refresh: string) {
  // Token 由服务端 Set-Cookie 响应头设置，无需客户端存储
}

function clearTokens() {
  // Token 存储在 HttpOnly Cookie 中，通过 /auth/logout 清除
}

/* ==================== Token 刷新队列（避免并发刷新） ==================== */

let isRefreshing = false;
let refreshQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: Error) => void;
}> = [];

async function refreshAccessToken(): Promise<string> {
  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",  // 发送/接收 HttpOnly Cookie
    // Refresh token 通过 Cookie 自动携带，无需手动传递
  });

  if (!response.ok) {
    throw new ApiError(401, 401, "令牌刷新失败");
  }

  const data = await response.json();
  // 新 Token 由服务端 Set-Cookie 自动设置，无需客户端存储
  return data.access_token;
}

/* ==================== 通用请求函数 ==================== */

export async function request<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    params?: Record<string, string | number | undefined>;
    /** 调用方可传入独立的 AbortSignal 来取消请求 */
    signal?: AbortSignal;
    /** 请求超时（毫秒），默认 30 秒 */
    timeout?: number;
  } = {},
): Promise<T> {
  const { method = "GET", body, params, signal: callerSignal, timeout = DEFAULT_TIMEOUT } = options;

  // 支持相对路径 (生产环境 nginx 反向代理) 或绝对 URL (开发环境直连)
  const urlBase = API_BASE.startsWith("/") ? window.location.origin : undefined;
  const url = new URL(`${API_BASE}${path}`, urlBase);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined) url.searchParams.set(key, String(value));
    });
  }

  const headers: Record<string, string> = {};
  if (body !== undefined && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // 创建带超时的 AbortController，与调用方的 signal 组合
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(new DOMException("请求超时", "TimeoutError")), timeout);

  // 如果调用方传入了 signal，在它 abort 时也中止控制器
  if (callerSignal) {
    if (callerSignal.aborted) {
      clearTimeout(timeoutId);
      controller.abort(callerSignal.reason);
    } else {
      callerSignal.addEventListener("abort", () => {
        clearTimeout(timeoutId);
        controller.abort(callerSignal.reason);
      }, { once: true });
    }
  }

  const makeRequest = (signal: AbortSignal) =>
    fetch(url.toString(), {
      method,
      headers,
      credentials: "include",  // 发送 HttpOnly Cookie (XSS 防护)
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
      signal,
    });

  let response = await makeRequest(controller.signal);
  clearTimeout(timeoutId);

  // Token 过期自动刷新（仅对已认证请求生效；登录/注册等未认证请求的 401 直接向上抛）
  const hadAuth = !!token;
  if (response.status === 401 && hadAuth) {
    if (!isRefreshing) {
      isRefreshing = true;
      try {
        const newToken = await refreshAccessToken();
        refreshQueue.forEach((q) => q.resolve(newToken));
        refreshQueue = [];
        headers["Authorization"] = `Bearer ${newToken}`;
        clearTimeout(timeoutId);
        response = await makeRequest(controller.signal);
      } catch (err) {
        refreshQueue.forEach((q) => q.reject(err as Error));
        refreshQueue = [];
        clearTokens();
        window.location.href = "/login";
        throw err;
      } finally {
        isRefreshing = false;
      }
    } else {
      // 等待正在进行的刷新
      const newToken = await new Promise<string>((resolve, reject) => {
        refreshQueue.push({ resolve, reject });
      });
      headers["Authorization"] = `Bearer ${newToken}`;
      clearTimeout(timeoutId);
      response = await makeRequest(controller.signal);
    }
  }

  if (!response.ok) {
    let errorBody: { code?: number; message?: string; detail?: unknown };
    try {
      errorBody = await response.json();
    } catch {
      throw new ApiError(response.status, response.status, response.statusText);
    }
    throw new ApiError(
      response.status,
      errorBody.code ?? response.status,
      errorBody.message ?? errorBody,
    );
  }

  if (response.status === 204) return undefined as T;
  return response.json();
}

/* ==================== 导出 Token 管理 ==================== */

export { clearTokens, getToken, setTokens };
