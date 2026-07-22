import { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useMutation } from "@tanstack/react-query";
import { projectsApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleCard } from "@/components/ui/apple-card";
import { notify } from "@/lib/toast";
import { cn } from "@/lib/utils";
import {
  Sparkles, FolderKanban, Code2, Plug, CheckCircle2,
  ArrowRight, Copy, Terminal, Globe, FileJson,
  Check, ChevronRight, ChevronLeft, Play,
} from "lucide-react";

// ── 步骤定义 ──────────────────────────────────────────────────────────────────

interface Step {
  key: string;
  title: string;
  description: string;
}

const STEPS: Step[] = [
  { key: "welcome", title: "欢迎", description: "" },
  { key: "project", title: "创建项目", description: "创建第一个项目以获得 DSN" },
  { key: "connect", title: "接入方式", description: "选择适合的接入方式" },
  { key: "verify", title: "验证连接", description: "确认数据上报链路通畅" },
];

// ── DSN 展示 ──────────────────────────────────────────────────────────────────

function DsnDisplay({ dsn }: { dsn: string }) {
  const [copied, setCopied] = useState(false);
  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(dsn);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback
    }
  }, [dsn]);

  return (
    <div
      className="flex items-center gap-2 p-3 rounded-lg font-mono text-[13px] break-all"
      style={{ background: "var(--secondary)", color: "var(--text-primary)" }}
    >
      <code className="flex-1 select-all">{dsn}</code>
      <button
        onClick={handleCopy}
        className="shrink-0 size-8 rounded-md flex items-center justify-center transition-colors hover:bg-white/10"
        title="复制 DSN"
      >
        {copied ? <Check className="size-4" style={{ color: "var(--accent-green)" }} /> : <Copy className="size-4" style={{ color: "var(--text-tertiary)" }} />}
      </button>
    </div>
  );
}

// ── 代码示例 Tab ──────────────────────────────────────────────────────────────

type ConnectMethod = "python" | "curl" | "hook";

function ConnectTab({ dsn }: { dsn: string }) {
  const [method, setMethod] = useState<ConnectMethod>("python");

  const snippets: Record<ConnectMethod, { label: string; icon: React.ReactNode; code: string }> = {
    python: {
      label: "Python SDK",
      icon: <Terminal className="size-4" />,
      code: `# 安装: pip install cost-control-sdk
from cost_control import CostControl

cc = CostControl(dsn="${dsn}")

# 上报会话数据
cc.track_session(
    session_id="abc123",
    model="claude-opus-4-7",
    input_tokens=5000,
    output_tokens=1200,
    cost_total=0.15,
)`,
    },
    curl: {
      label: "cURL",
      icon: <Globe className="size-4" />,
      code: `curl -X POST "http://localhost:8000/api/v1/ingest/session" \\
  -H "Authorization: Bearer <YOUR_API_KEY>" \\
  -H "Content-Type: application/json" \\
  -d '{
    "session_id": "abc123",
    "model": "claude-opus-4-7",
    "input_tokens": 5000,
    "output_tokens": 1200,
    "cost_total": 0.15
  }'`,
    },
    hook: {
      label: "Claude Code Hook",
      icon: <FileJson className="size-4" />,
      code: `// hooks/stop.py — 会话结束时自动上报
import os, json
from cost_control import CostControl

cc = CostControl(dsn="${dsn}")

session_id = os.environ.get("CLAUDE_SESSION_ID", "unknown")
model = os.environ.get("CLAUDE_MODEL", "unknown")

with open(os.environ["CLAUDE_TRANSCRIPT_PATH"], "r") as f:
    raw = f.read()

# 从 transcript 提取 Token 用量
cc.track_claude_session(
    session_id=session_id,
    model=model,
    transcript_path=os.environ.get("CLAUDE_TRANSCRIPT_PATH"),
)`,
    },
  };

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        {Object.entries(snippets).map(([key, val]) => (
          <button
            key={key}
            onClick={() => setMethod(key as ConnectMethod)}
            className={cn(
              "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[13px] font-medium transition-colors",
              method === key
                ? "text-white"
                : "text-[var(--text-tertiary)] hover:text-[var(--text-secondary)]"
            )}
            style={method === key ? { background: "var(--accent-blue)" } : { background: "var(--secondary)" }}
          >
            {val.icon}
            {val.label}
          </button>
        ))}
      </div>
      <pre
        className="p-4 rounded-lg text-[13px] leading-relaxed overflow-x-auto"
        style={{ background: "#1C1C1E", color: "#e0e0e0", border: "1px solid var(--border-subtle)" }}
      >
        <code>{snippets[method].code}</code>
      </pre>
    </div>
  );
}

// ── 步骤指示器 ────────────────────────────────────────────────────────────────

function StepIndicator({ current, total }: { current: number; total: number }) {
  return (
    <div className="flex items-center justify-center gap-2 mb-8">
      {Array.from({ length: total }).map((_, i) => (
        <div key={i} className="flex items-center gap-2">
          <div
            className={cn(
              "size-2.5 rounded-full transition-colors",
              i <= current
                ? "bg-[var(--accent-blue)]"
                : "bg-[var(--border-color)]"
            )}
          />
          {i < total - 1 && (
            <div
              className="w-6 h-px"
              style={{ background: i < current ? "var(--accent-blue)" : "var(--border-color)" }}
            />
          )}
        </div>
      ))}
    </div>
  );
}

// ── 主页面 ────────────────────────────────────────────────────────────────────

export default function OnboardingPage() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [projectName, setProjectName] = useState("");
  const [projectPath, setProjectPath] = useState("");
  const [healthChecked, setHealthChecked] = useState(false);

  // 创建项目
  const createMutation = useMutation({
    mutationFn: (body: { project: string; path: string }) => projectsApi.create(body),
    onSuccess: () => notify.success("项目已创建"),
    onError: (err) => notify.error(err instanceof Error ? err.message : "创建失败"),
  });

  const handleVerify = useCallback(async () => {
    try {
      const resp = await fetch("http://localhost:8000/health");
      if (resp.ok) {
        setHealthChecked(true);
        notify.success("连接验证成功！");
      } else {
        throw new Error(`HTTP ${resp.status}`);
      }
    } catch {
      notify.error("无法连接到服务器，请确保后端正在运行");
    }
  }, []);

  const handleNext = useCallback(() => {
    if (step === 0) {
      setStep(1);
    } else if (step === 1) {
      if (projectName.trim()) {
        createMutation.mutate({ project: projectName.trim(), path: projectPath.trim() });
      }
      setStep(2);
    } else if (step === 2) {
      setStep(3);
    } else {
      navigate("/");
    }
  }, [step, projectName, projectPath, createMutation, navigate]);

  const handleBack = useCallback(() => {
    setStep((s) => Math.max(0, s - 1));
  }, []);

  return (
    <motion.div
      className="min-h-screen flex items-center justify-center p-4"
      style={{ background: "var(--bg-primary)" }}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4 }}
    >
      <PageMeta titleKey="pageTitle.onboarding" />

      <div className="w-full max-w-[540px]">
        <StepIndicator current={step} total={STEPS.length} />

        <AnimatePresence mode="wait">
          {/* ── Step 0: Welcome ── */}
          {step === 0 && (
            <motion.div
              key="welcome"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.25 }}
            >
              <AppleCard className="p-8 text-center">
                <div
                  className="size-16 rounded-2xl mx-auto mb-5 flex items-center justify-center"
                  style={{ background: "linear-gradient(135deg, rgba(10,132,255,0.15), rgba(94,92,230,0.15))" }}
                >
                  <Sparkles className="size-8" style={{ color: "var(--accent-blue)" }} strokeWidth={1.5} />
                </div>
                <h1 className="text-[24px] font-bold mb-2" style={{ color: "var(--text-primary)" }}>
                  欢迎使用 AI Cost Control
                </h1>
                <p className="text-[15px] leading-relaxed mb-6" style={{ color: "var(--text-secondary)" }}>
                  实时追踪 AI 模型调用成本，智能优化提示词，管理团队预算。
                  <br />
                  让我们在 3 分钟内完成接入设置。
                </p>
              </AppleCard>
            </motion.div>
          )}

          {/* ── Step 1: Create Project ── */}
          {step === 1 && (
            <motion.div
              key="project"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.25 }}
            >
              <AppleCard className="p-6 space-y-4">
                <div className="flex items-center gap-3 mb-2">
                  <div className="size-10 rounded-xl flex items-center justify-center" style={{ background: "rgba(10,132,255,0.12)" }}>
                    <FolderKanban className="size-5" style={{ color: "var(--accent-blue)" }} strokeWidth={1.5} />
                  </div>
                  <div>
                    <h2 className="text-[17px] font-semibold" style={{ color: "var(--text-primary)" }}>创建你的第一个项目</h2>
                    <p className="text-[13px]" style={{ color: "var(--text-tertiary)" }}>项目用于组织和隔离你的 AI 会话数据</p>
                  </div>
                </div>

                <label className="flex flex-col gap-1.5">
                  <span className="text-[13px] font-medium" style={{ color: "var(--text-secondary)" }}>项目名称 *</span>
                  <AppleInput
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    placeholder="例如: my-claude-code-app"
                    autoFocus
                  />
                </label>

                <label className="flex flex-col gap-1.5">
                  <span className="text-[13px] font-medium" style={{ color: "var(--text-secondary)" }}>项目路径 (可选)</span>
                  <AppleInput
                    value={projectPath}
                    onChange={(e) => setProjectPath(e.target.value)}
                    placeholder="/Users/me/projects/my-app"
                  />
                </label>

                <DsnDisplay
                  dsn={
                    projectName
                      ? `cc://<your-key>@localhost:8000/${projectName.trim()}`
                      : "cc://<your-key>@localhost:8000/<project-name>"
                  }
                />
                <p className="text-[12px]" style={{ color: "var(--text-tertiary)" }}>
                  创建项目后将自动生成 API Key。DSN 用于 SDK 连接认证。
                </p>
              </AppleCard>
            </motion.div>
          )}

          {/* ── Step 2: Connect ── */}
          {step === 2 && (
            <motion.div
              key="connect"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.25 }}
            >
              <AppleCard className="p-6 space-y-4">
                <div className="flex items-center gap-3 mb-2">
                  <div className="size-10 rounded-xl flex items-center justify-center" style={{ background: "rgba(94,92,230,0.12)" }}>
                    <Code2 className="size-5" style={{ color: "var(--accent-purple)" }} strokeWidth={1.5} />
                  </div>
                  <div>
                    <h2 className="text-[17px] font-semibold" style={{ color: "var(--text-primary)" }}>选择接入方式</h2>
                    <p className="text-[13px]" style={{ color: "var(--text-tertiary)" }}>将代码片段添加到你的项目中即可开始采集数据</p>
                  </div>
                </div>

                <ConnectTab
                  dsn={`cc://<your-key>@localhost:8000/${projectName || "my-project"}`}
                />

                <div
                  className="p-3 rounded-lg text-[13px] leading-relaxed"
                  style={{ background: "rgba(10,132,255,0.06)", color: "var(--text-secondary)" }}
                >
                  <strong style={{ color: "var(--accent-blue)" }}>提示：</strong>
                  你可以在设置页面的「接入配置」中找到更多接入选项和 API Key 管理功能。
                </div>
              </AppleCard>
            </motion.div>
          )}

          {/* ── Step 3: Verify ── */}
          {step === 3 && (
            <motion.div
              key="verify"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.25 }}
            >
              <AppleCard className="p-6 space-y-5 text-center">
                <div
                  className={cn(
                    "size-16 rounded-2xl mx-auto flex items-center justify-center transition-colors",
                    healthChecked
                      ? "bg-[rgba(48,209,88,0.12)]"
                      : "bg-[rgba(10,132,255,0.12)]"
                  )}
                >
                  {healthChecked
                    ? <CheckCircle2 className="size-8" style={{ color: "var(--accent-green)" }} strokeWidth={1.5} />
                    : <Plug className="size-8" style={{ color: "var(--accent-blue)" }} strokeWidth={1.5} />
                  }
                </div>

                <div>
                  <h2 className="text-[17px] font-semibold mb-1" style={{ color: "var(--text-primary)" }}>
                    {healthChecked ? "连接验证通过！" : "验证服务器连接"}
                  </h2>
                  <p className="text-[14px]" style={{ color: "var(--text-tertiary)" }}>
                    {healthChecked
                      ? "数据上报链路已确认通畅。你现在可以开始使用 AI Cost Control 了。"
                      : "点击下方按钮测试与 API 服务器的连接是否正常。"}
                  </p>
                </div>

                {!healthChecked && (
                  <AppleButton onClick={handleVerify} className="mx-auto">
                    <Play className="size-4 mr-1.5" />
                    测试连接
                  </AppleButton>
                )}

                {false && (
                  <div className="flex items-center justify-center gap-2 text-[14px]" style={{ color: "var(--text-tertiary)" }}>
                    <div className="size-4 border-2 border-t-transparent rounded-full animate-spin" style={{ borderColor: "var(--accent-blue)", borderTopColor: "transparent" }} />
                    正在测试连接...
                  </div>
                )}

                {healthChecked && (
                  <div
                    className="p-4 rounded-lg text-left text-[13px]"
                    style={{ background: "var(--secondary)" }}
                  >
                    <p style={{ color: "var(--text-secondary)" }}>
                      <strong style={{ color: "var(--accent-green)" }}>已就绪</strong>
                      {" "}— 下一步：回到仪表盘查看实时成本数据，设置预算告警，开启智能优化。
                    </p>
                  </div>
                )}
              </AppleCard>
            </motion.div>
          )}
        </AnimatePresence>

        {/* ── 底部导航按钮 ── */}
        <div className="flex items-center justify-between mt-6">
          <div>
            {step > 0 && (
              <AppleButton variant="secondary" size="sm" onClick={handleBack}>
                <ChevronLeft className="size-4 mr-1" />
                上一步
              </AppleButton>
            )}
          </div>
          <div className="flex items-center gap-2">
            {step < STEPS.length - 1 ? (
              <AppleButton size="sm" onClick={handleNext}>
                {step === 1 ? "跳过，稍后创建" : "下一步"}
                <ChevronRight className="size-4 ml-1" />
              </AppleButton>
            ) : (
              <AppleButton size="sm" onClick={() => navigate("/")}>
                {healthChecked ? "进入仪表盘" : "跳过验证"}
                <ArrowRight className="size-4 ml-1.5" />
              </AppleButton>
            )}
          </div>
        </div>

        {/* ── 跳过链接 ── */}
        <div className="text-center mt-4">
          <button
            onClick={() => navigate("/")}
            className="text-[13px] transition-colors hover:underline"
            style={{ color: "var(--text-tertiary)" }}
          >
            跳过引导，直接进入仪表盘
          </button>
        </div>
      </div>
    </motion.div>
  );
}
