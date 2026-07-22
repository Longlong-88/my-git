import { useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { useAuthStore } from "@/store/auth-store";
import { PageMeta } from "@/components/page-meta";
import { notify } from "@/lib/toast";
import { cn } from "@/lib/utils";
import { Cpu, Mail, Lock, User, ArrowRight, Eye, EyeOff } from "lucide-react";

export default function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const login = useAuthStore((s) => s.login);
  const register = useAuthStore((s) => s.register);

  const from = (location.state as { from?: { pathname: string } })?.from?.pathname || "/";

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const resetForm = () => {
    setEmail("");
    setUsername("");
    setPassword("");
    setConfirmPassword("");
    setError("");
  };

  const switchMode = (m: "login" | "register") => {
    resetForm();
    setMode(m);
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
    <main id="main-content" className="min-h-screen flex items-center justify-center p-6" style={{ background: "var(--page-bg, #f5f5f7)" }}>
      <PageMeta titleKey="pageTitle.login" />

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: [0.25, 0.1, 0.25, 1] }}
        className="w-full max-w-[400px]"
      >
        {/* 品牌头部 */}
        <div className="text-center mb-10">
          <motion.div
            initial={{ scale: 0.9 }}
            animate={{ scale: 1 }}
            transition={{ duration: 0.4, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
            className="size-16 rounded-2xl mx-auto mb-5 flex items-center justify-center shadow-lg"
            style={{ background: "var(--brand-accent)", boxShadow: "0 4px 16px rgba(0,122,255,0.25)" }}
          >
            <Cpu className="size-8 text-white" strokeWidth={1.75} />
          </motion.div>
          <h1 className="text-[24px] font-bold tracking-tight" style={{ color: "var(--text-primary)" }}>
            {t("auth.appName")}
          </h1>
          <p className="text-body mt-2" style={{ color: "var(--text-tertiary)" }}>
            {t("auth.appSubtitle")}
          </p>
        </div>

        {/* 模式切换 — 分段控制器 */}
        <div className="flex p-1 mb-6 rounded-xl" style={{ background: "var(--secondary)" }}>
          {(["login", "register"] as const).map((m) => (
            <button
              key={m}
              onClick={() => switchMode(m)}
              className={cn(
                "relative flex-1 py-2 text-[13px] font-medium rounded-[10px] transition-colors duration-200",
                mode === m
                  ? "text-[var(--text-primary)]"
                  : "text-[var(--text-tertiary)] hover:text-[var(--text-secondary)]",
              )}
            >
              {mode === m && (
                <motion.div
                  layoutId="login-mode"
                  className="absolute inset-0 rounded-[10px]"
                  style={{ background: "var(--bg-elevated)" }}
                  transition={{ type: "spring", stiffness: 380, damping: 30 }}
                />
              )}
              <span className="relative z-10">
                {m === "login" ? t("auth.login") : t("auth.register")}
              </span>
            </button>
          ))}
        </div>

        {/* 表单 — 液态玻璃卡片 */}
        <div className="border border-black/[0.05] dark:border-white/[0.06] rounded-2xl p-6" style={{ background: "var(--bg-surface)" }}>
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              role="alert"
              className="mb-5 p-3 rounded-xl text-[13px] border"
              style={{
                color: "var(--color-danger)",
                background: "var(--danger-50)",
                borderColor: "rgba(255,59,48,0.15)",
              }}
            >
              {error}
            </motion.div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {/* 用户名（仅注册） */}
            {mode === "register" && (
              <InputField
                icon={<User className="size-4" strokeWidth={1.75} />}
                type="text"
                placeholder={t("auth.username")}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
              />
            )}

            {/* 邮箱 */}
            <InputField
              icon={<Mail className="size-4" strokeWidth={1.75} />}
              type="email"
              placeholder={t("auth.email")}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoFocus={mode === "login"}
              testId="login-email"
            />

            {/* 密码 */}
            <InputField
              icon={<Lock className="size-4" strokeWidth={1.75} />}
              type={showPassword ? "text" : "password"}
              placeholder={t("auth.password")}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              suffix={
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="p-0.5 hover:opacity-70 transition-opacity"
                  style={{ color: "var(--text-tertiary)" }}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              }
              testId="login-password"
            />

            {/* 确认密码（仅注册） */}
            {mode === "register" && (
              <InputField
                icon={<Lock className="size-4" strokeWidth={1.75} />}
                type="password"
                placeholder={t("auth.confirmPassword")}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            )}

            {/* 忘记密码 */}
            {mode === "login" && (
              <div className="text-right">
                <button
                  type="button"
                  className="text-caption hover:underline"
                  style={{ color: "var(--brand-accent)" }}
                >
                  {t("auth.forgotPassword", "忘记密码？")}
                </button>
              </div>
            )}

            {/* 提交按钮 */}
            <button
              type="submit"
              disabled={loading}
              className="w-full h-11 rounded-xl flex items-center justify-center gap-2 text-[14px] font-semibold text-white transition-all duration-200 hover:opacity-90 active:scale-[0.98] disabled:opacity-50"
              style={{ background: "var(--brand-accent)" }}
              data-testid="login-submit"
            >
              {loading ? (
                <span className="flex items-center gap-2">
                  <span className="size-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  {mode === "login" ? t("auth.loggingIn") : t("auth.registering")}
                </span>
              ) : (
                <span className="flex items-center gap-1.5">
                  {mode === "login" ? t("auth.loginBtn") : t("auth.register")}
                  <ArrowRight className="size-4" strokeWidth={2} />
                </span>
              )}
            </button>
          </form>
        </div>

        {/* 底部切换提示 */}
        <p className="text-caption text-center mt-6" style={{ color: "var(--text-tertiary)" }}>
          {mode === "login" ? t("auth.noAccount") : t("auth.hasAccount")}{" "}
          <button
            className="font-medium hover:underline"
            style={{ color: "var(--brand-accent)" }}
            onClick={() => switchMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? t("auth.goRegister") : t("auth.goLogin")}
          </button>
        </p>
      </motion.div>
    </main>
  );
}

// ── 液态玻璃输入框 ────────────────────────────────────────────────────────────

function InputField({
  icon,
  type,
  placeholder,
  value,
  onChange,
  suffix,
  autoFocus,
  testId,
}: {
  icon: React.ReactNode;
  type: string;
  placeholder: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  suffix?: React.ReactNode;
  autoFocus?: boolean;
  testId?: string;
}) {
  return (
    <div className="apple-input flex items-center gap-3" style={{ borderRadius: 12, padding: "10px 14px" }}>
      <span style={{ color: "var(--text-tertiary)" }} className="shrink-0">
        {icon}
      </span>
      <input
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        autoFocus={autoFocus}
        className="flex-1 bg-transparent outline-none text-[14px] placeholder:text-[var(--text-tertiary)]"
        style={{ color: "var(--text-primary)" }}
        data-testid={testId}
      />
      {suffix}
    </div>
  );
}
