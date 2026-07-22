import { create } from "zustand";
import { authApi, setTokens, clearTokens } from "@/services/api";
import { notify } from "@/lib/toast";
import { ApiError } from "@/services/client";
import i18n from "@/i18n";
import type { UserResponse } from "@/types/api";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserResponse | null;
  isAuthenticated: boolean;
  isInitialized: boolean;  // Cookie 验证是否已完成

  login: (email: string, password: string) => Promise<void>;
  register: (body: import("@/types/api").RegisterRequest) => Promise<void>;
  logout: () => void;
  fetchUser: () => Promise<void>;
  setAuth: (access: string, refresh: string) => void;
  initialize: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,  // HttpOnly Cookie 自动携带，JS 不可读
  refreshToken: null,
  user: null,
  isAuthenticated: false,  // 启动时通过 initialize() 验证
  isInitialized: false,

  login: async (email: string, password: string) => {
    try {
      const data = await authApi.login({ email, password });
      setTokens(data.access_token, data.refresh_token);
      set({
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        isAuthenticated: true,
      });
      // 登录成功后自动获取用户信息
      await get().fetchUser();
      notify.success(i18n.t("auth.notify.loginSuccess"));
    } catch (error) {
      // 登录失败时清除可能残留的 token 并重新抛出错误，让调用方可以显示错误信息
      clearTokens();
      set({ accessToken: null, refreshToken: null, user: null, isAuthenticated: false });
      throw error;
    }
  },

  register: async (body) => {
    try {
      await authApi.register(body);
      // 注册后自动登录
      const data = await authApi.login({ email: body.email, password: body.password });
      setTokens(data.access_token, data.refresh_token);
      set({
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        isAuthenticated: true,
      });
      // 注册成功后自动获取用户信息
      await get().fetchUser();
      notify.success(i18n.t("auth.notify.registerSuccess"));
    } catch (error) {
      // 注册失败时清除可能残留的 token 并重新抛出错误，让调用方可以显示错误信息
      clearTokens();
      set({ accessToken: null, refreshToken: null, user: null, isAuthenticated: false });
      throw error;
    }
  },

  logout: () => {
    // 调用服务端登出 API 清除 HttpOnly Cookie (fire-and-forget)
    authApi.logout().catch(() => {});
    clearTokens();
    set({ accessToken: null, refreshToken: null, user: null, isAuthenticated: false });
    notify.info(i18n.t("auth.notify.loggedOut"));
  },

  fetchUser: async () => {
    try {
      const user = await authApi.me();
      set({ user });
    } catch (error) {
      // 401 表示 token 无效或过期，强制登出
      if (error instanceof ApiError && error.isAuthError) {
        get().logout();
      }
      // 其他错误（如网络异常）不强制登出，保留当前认证状态
    }
  },

  setAuth: (access: string, refresh: string) => {
    setTokens(access, refresh);
    set({
      accessToken: access,
      refreshToken: refresh,
      isAuthenticated: true,
    });
  },

  /** 应用启动时验证 HttpOnly Cookie 有效性 */
  initialize: async () => {
    try {
      await authApi.me();
      set({ isAuthenticated: true, isInitialized: true });
    } catch {
      set({ isAuthenticated: false, isInitialized: true });
    }
  },
}));
