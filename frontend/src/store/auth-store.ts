import { create } from "zustand";
import { authApi, setTokens, clearTokens } from "@/services/api";
import { notify } from "@/lib/toast";
import { ApiError } from "@/services/client";
import type { UserResponse } from "@/types/api";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserResponse | null;
  isAuthenticated: boolean;

  login: (email: string, password: string) => Promise<void>;
  register: (body: import("@/types/api").RegisterRequest) => Promise<void>;
  logout: () => void;
  fetchUser: () => Promise<void>;
  setAuth: (access: string, refresh: string) => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: localStorage.getItem("access_token"),
  refreshToken: localStorage.getItem("refresh_token"),
  user: null,
  isAuthenticated: !!localStorage.getItem("access_token"),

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
      notify.success("登录成功");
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
      notify.success("注册成功");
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
    notify.info("已退出登录");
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
}));
