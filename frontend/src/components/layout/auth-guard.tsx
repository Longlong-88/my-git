import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuthStore } from "@/store/auth-store";

export function AuthGuard() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const location = useLocation();

  if (!isAuthenticated) {
    // 将当前目标 URL 通过 state.from 传递给登录页，登录成功后可以跳转回来
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}
