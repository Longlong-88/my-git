import { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { useAuthStore } from "@/store/auth-store";
import { PageMeta } from "@/components/page-meta";
import { GlassButton } from "@/components/ui/glass-button";
import { notify } from "@/lib/toast";
import { GlassInput } from "@/components/ui/glass-input";
import { Cpu } from "lucide-react";

export default function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const login = useAuthStore((s) => s.login);
  const register = useAuthStore((s) => s.register);

  // 从 AuthGuard 重定向过来时携带的目标路径，登录成功后跳转回去
  const from = (location.state as { from?: { pathname: string } })?.from?.pathname || "/";

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const resetForm = () => {
    setEmail("");
    setUsername("");
    setPassword("");
    setConfirmPassword("");
    setError("");
  };

  const switchMode = () => {
    resetForm();
    setMode(mode === "login" ? "register" : "login");
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (mode === "login") {
      if (!email || !password) {
        setError(t("auth.fillAllFields"));
        return;
      }
      setLoading(true);
      try {
        await login(email, password);
        navigate(from, { replace: true });
      } catch (err) {
        setError(err instanceof Error ? err.message : t("auth.loginFailed"));
        notify.error(err instanceof Error ? err.message : t("auth.loginFailed"));
      } finally {
        setLoading(false);
      }
    } else {
      if (!email || !username || !password || !confirmPassword) {
        setError(t("auth.fillAllFields"));
        return;
      }
      if (password !== confirmPassword) {
        setError(t("auth.passwordsMismatch"));
        return;
      }
      if (password.length < 8) {
        setError(t("auth.passwordTooShort"));
        return;
      }
      setLoading(true);
      try {
        await register({ email, username, password, password_confirm: confirmPassword });
        navigate(from, { replace: true });
      } catch (err) {
        setError(err instanceof Error ? err.message : t("auth.registerFailed"));
        notify.error(err instanceof Error ? err.message : t("auth.registerFailed"));
      } finally {
        setLoading(false);
      }
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <PageMeta titleKey="pageTitle.login" />
      <motion.div
        initial={{ opacity: 0, y: 20, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.5, ease: [0.25, 0.1, 0.25, 1] }}
        className="w-full max-w-[420px]"
      >
        {/* 品牌头部 */}
        <div className="text-center mb-8">
          <div className="size-14 rounded-2xl bg-[var(--brand-accent)] flex items-center justify-center mx-auto mb-4 shadow-lg shadow-[var(--brand-accent)]/20">
            <Cpu className="size-7 text-white" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">{t("auth.appName")}</h1>
          <p className="text-sm text-muted-foreground mt-1.5">{t("auth.appSubtitle")}</p>
        </div>

        {/* 玻璃卡片 */}
        <div className="glass-surface-2 rounded-2xl p-8">
          <h2 className="text-lg font-semibold mb-6">
            {mode === "login" ? t("auth.login") : t("auth.register")}
          </h2>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-destructive/10 text-destructive text-sm border border-destructive/20">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="text-sm font-medium mb-1.5 block">
                  {t("auth.username")}
                </label>
                <GlassInput
                  type="text"
                  placeholder={t("auth.username")}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </div>
            )}
            <div>
              <label className="text-sm font-medium mb-1.5 block">
                {t("auth.email")}
              </label>
              <GlassInput
                type="text"
                placeholder={t("auth.email")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                data-testid="login-email"
              />
            </div>
            <div>
              <label className="text-sm font-medium mb-1.5 block">
                {t("auth.password")}
              </label>
              <GlassInput
                type="password"
                placeholder={t("auth.password")}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                data-testid="login-password"
              />
            </div>
            {mode === "register" && (
              <div>
                <label className="text-sm font-medium mb-1.5 block">
                  {t("auth.confirmPassword")}
                </label>
                <GlassInput
                  type="password"
                  placeholder={t("auth.confirmPassword")}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
            )}
            <GlassButton
              type="submit"
              glassVariant="filled"
              className="w-full"
              disabled={loading}
              data-testid="login-submit"
            >
              {loading
                ? mode === "login"
                  ? t("auth.loggingIn")
                  : t("auth.registering")
                : mode === "login"
                  ? t("auth.loginBtn")
                  : t("auth.register")}
            </GlassButton>
          </form>

          <p className="text-sm text-muted-foreground mt-6 text-center">
            {mode === "login" ? t("auth.noAccount") : t("auth.hasAccount")}{" "}
            <span
              className="text-[var(--brand-accent)] cursor-pointer hover:underline font-medium"
              onClick={switchMode}
            >
              {mode === "login" ? t("auth.goRegister") : t("auth.goLogin")}
            </span>
          </p>
        </div>
      </motion.div>
    </div>
  );
}
