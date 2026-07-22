/** API 端点定义 — 按域分组的类型化 API 调用。
 *
 *  架构：client.ts (HTTP + Token) → api.ts (端点定义) → hooks/ (React Query 封装)
 */

import { request, ApiError, clearTokens, getToken, setTokens } from "./client";
import type * as T from "@/types/api";

/* ==================== Auth ==================== */

export const authApi = {
  login: (body: { email: string; password: string }) =>
    request<T.TokenResponse>("/auth/login", { method: "POST", body }),
  register: (body: T.RegisterRequest) =>
    request<T.UserResponse>("/auth/register", { method: "POST", body }),
  refresh: (refresh_token: string) =>
    request<T.TokenResponse>("/auth/refresh", { method: "POST", body: { refresh_token } }),
  me: () => request<T.UserResponse>("/auth/me"),
  /** 登出 — 清除服务端 HttpOnly Cookie */
  logout: () => request<{ detail: string }>("/auth/logout", { method: "POST" }),
};

/* ==================== Overview ==================== */

export const overviewApi = {
  get: () => request<T.OverviewResponse>("/overview"),
  dailyTrends: (startDate?: string, endDate?: string) =>
    request<T.DailyTrendItem[]>("/trends/daily", {
      params: { start_date: startDate, end_date: endDate },
    }),
};

/* ==================== Sessions ==================== */

export const sessionsApi = {
  list: (params?: {
    project?: string; model?: string; start_date?: string; end_date?: string;
    limit?: number; offset?: number;
  }) => request<T.PaginatedSessions>("/sessions", {
    params: params as Record<string, string | number | undefined>,
  }),
  detail: (sessionId: string) => request<T.SessionDetail>(`/sessions/${sessionId}`),
};

/* ==================== Projects ==================== */

export const projectsApi = {
  list: () => request<T.ProjectItem[]>("/projects"),
  names: () => request<string[]>("/projects/names"),
  detail: (name: string) => request<T.ProjectItem>(`/projects/${name}`),
  create: (body: T.ProjectCreate) =>
    request<T.ProjectItem>("/projects", { method: "POST", body }),
  update: (name: string, body: T.ProjectUpdate) =>
    request<T.ProjectItem>(`/projects/${name}`, { method: "PUT", body }),
  delete: (name: string) =>
    request<{ message: string }>(`/projects/${name}`, { method: "DELETE" }),
};

/* ==================== Models ==================== */

export const modelsApi = {
  list: () => request<string[]>("/models"),
  distribution: () => request<T.ModelDistributionItem[]>("/models/distribution"),
};

/* ==================== Budgets ==================== */

export const budgetsApi = {
  list: () => request<T.BudgetItem[]>("/budgets"),
  overview: () => request<T.BudgetItem[]>("/budgets/overview"),
  dailySpend: (projectName?: string) =>
    request<T.DailyTrendItem[]>("/budgets/daily-spend", {
      params: { project_name: projectName },
    }),
  detail: (id: number) => request<T.BudgetDetail>(`/budgets/${id}`),
  create: (body: T.BudgetCreate) =>
    request<T.BudgetItem>("/budgets", { method: "POST", body }),
  /** 更新预算 — 复用 POST upsert 端点（ON CONFLICT(name) DO UPDATE） */
  update: (_id: number, body: T.BudgetUpdate) =>
    request<T.BudgetItem>("/budgets", { method: "POST", body }),
  toggle: (id: number, enabled: boolean) =>
    request<T.BudgetItem>(`/budgets/${id}/toggle`, { method: "PUT", body: { enabled } }),
  delete: (id: number) =>
    request<T.MessageResponse>(`/budgets/${id}`, { method: "DELETE" }),
};

/* ==================== Alerts ==================== */

export const alertsApi = {
  list: (params?: { budget_id?: number; alert_level?: string; limit?: number }) =>
    request<T.AlertItem[]>("/alerts", {
      params: params as Record<string, string | number | undefined>,
    }),
  check: () => request<T.AlertCheckResult>("/alerts/check", { method: "POST" }),
};

/* ==================== Optimization ==================== */

export const optimizationApi = {
  rules: () => request<T.RuleItem[]>("/optimization/rules"),
  templates: () => request<T.RuleTemplate[]>("/optimization/rules/templates"),
  log: (limit?: number) =>
    request<T.OptimizationLogItem[]>("/optimization/log", { params: { limit } }),
  savingsByType: () => request<T.OptimizationSavingsItem[]>("/optimization/savings-by-type"),
  autoApplySummary: () => request<T.AutoApplySummary>("/optimization/auto-apply-summary"),
  autoApplyCandidates: (threshold?: number) =>
    request<T.AutoApplyCandidate[]>("/optimization/auto-apply-candidates", {
      params: { threshold },
    }),
  createRule: (body: T.RuleCreate) =>
    request<T.RuleItem>("/optimization/rules", { method: "POST", body }),
  updateRule: (id: number, body: T.RuleUpdate) =>
    request<T.RuleItem>(`/optimization/rules/${id}`, { method: "PUT", body }),
  deleteRule: (id: number) =>
    request<T.MessageResponse>(`/optimization/rules/${id}`, { method: "DELETE" }),
  toggleRule: (id: number, enabled: boolean) =>
    request<T.RuleItem>(`/optimization/rules/${id}/toggle`, {
      method: "PUT", params: { enabled: String(enabled) },
    }),
  testRule: (body: T.RuleCreate) =>
    request<T.RuleTestResult>("/optimization/rules/test", { method: "POST", body }),
  autoApply: (body?: { threshold?: number; dry_run?: boolean }) =>
    request<T.AutoApplyResult>("/optimization/auto-apply", { method: "POST", body }),
  markApplied: (logId: number) =>
    request<T.MarkAppliedResult>(`/optimization/log/${logId}/mark-applied`, { method: "POST" }),
  executeFinding: (logId: number, dryRun?: boolean) =>
    request<T.ExecuteResult>(`/optimization/execute/${logId}`, {
      method: "POST", params: { dry_run: String(dryRun ?? false) },
    }),
  previewExecution: (logId: number) =>
    request<T.ExecuteResult>(`/optimization/execute/${logId}/preview`, { method: "POST" }),
  batchExecute: (body: T.BatchExecuteRequest) =>
    request<T.BatchExecuteResult>("/optimization/batch-execute", { method: "POST", body }),
  actionHistory: (limit?: number, offset?: number) =>
    request<T.OptimizationActionItem[]>("/optimization/actions", {
      params: { limit, offset },
    }),
  actionsByLog: (logId: number) =>
    request<T.OptimizationActionItem[]>(`/optimization/actions/by-log/${logId}`),
  revertAction: (actionId: number) =>
    request<T.RevertResult>(`/optimization/actions/${actionId}/revert`, { method: "POST" }),
};

/* ==================== Analysis ==================== */

export const analysisApi = {
  recommendations: () => request<T.RecommendationItem[]>("/analysis/recommendations"),
  savingsPotential: () => request<T.SavingsPotential>("/analysis/savings-potential"),
  costTrend: (days?: number) =>
    request<T.CostTrendResult>("/analysis/cost-trend", { params: { days } }),
  monthlyProjection: (days?: number) =>
    request<T.MonthlyProjection>("/analysis/monthly-projection", { params: { days } }),
  projectTrends: (days?: number) =>
    request<T.ProjectTrendItem[]>("/analysis/project-trends", { params: { days } }),
  savingsSummary: () => request<T.SavingsSummary>("/analysis/savings-summary"),
  savingsTrend: (days?: number) =>
    request<T.SavingsTrendItem[]>("/analysis/savings-trend", { params: { days } }),
  /** 后端返回按类别分组的异常对象 { cost_anomalies, token_anomalies, tool_anomalies }，非扁平数组 */
  anomalies: (threshold?: number, windowDays?: number) =>
    request<T.AnomaliesByCategory>("/analysis/anomalies", {
      params: { threshold, window_days: windowDays },
    }),
  runCycle: () =>
    request<T.AnalysisCycleResult>("/analysis/run-cycle", { method: "POST" }),
  scoreComplexity: (promptText: string, toolCount: number) =>
    request<T.ComplexityScoreResponse>("/analysis/score-complexity", {
      method: "POST", body: { prompt_text: promptText, tool_count: toolCount },
    }),
  recommendModel: (complexityScore: number, thresholds?: Record<string, unknown>) =>
    request<T.RecommendModelResponse>("/analysis/recommend-model", {
      method: "POST", body: { complexity_score: complexityScore, thresholds },
    }),
};

/* ==================== Analytics ==================== */

export const analyticsApi = {
  attribution: (dimension?: string) =>
    request<T.AttributionItem[]>("/attribution", { params: { dimension } }),
  periodComparison: (period?: string, metric?: string, groupBy?: string) =>
    request<T.PeriodComparison[]>("/period-comparison", {
      params: { period, metric, group_by: groupBy },
    }),
  forecast: (days?: number, method?: string) =>
    request<T.ForecastResponse>("/forecast", { params: { days, method } }),
  forecastBacktest: (method?: string, holdoutDays?: number) =>
    request<T.ForecastBacktestResult>("/forecast/backtest", {
      params: { method, holdout_days: holdoutDays },
    }),
  anomalies: (method?: string, threshold?: number, windowDays?: number) =>
    request<T.AnomalyResult[]>("/anomalies", {
      params: { method, threshold, window_days: windowDays },
    }),
  anomaliesSummary: (method?: string, threshold?: number, windowDays?: number) =>
    request<T.AnomalySummaryResult>("/anomalies/summary", {
      params: { method, threshold, window_days: windowDays },
    }),
  dailyAnomalies: (windowDays?: number) =>
    request<T.AnomalySummaryResult>("/anomalies/daily", {
      params: { window_days: windowDays },
    }),
  spikePattern: (lookbackDays?: number) =>
    request<{ detected: boolean }>("/anomalies/spike-pattern", {
      params: { lookback_days: lookbackDays },
    }),
  anomalyDashboardSummary: (windowDays?: number) =>
    request<T.AnomalyDashboardSummary>("/anomalies/dashboard-summary", {
      params: { window_days: windowDays },
    }),
};

/* ==================== Settings ==================== */

export const settingsApi = {
  get: () => request<T.FullConfigResponse>("/settings"),
  history: (limit?: number) =>
    request<T.SettingsHistoryResponse>("/settings/history", { params: { limit } }),
  section: (section: string) =>
    request<T.SettingsSection>("/settings/" + section),
  updateSection: (section: string, data: Record<string, unknown>) =>
    request<T.SettingsSectionSaveResponse>("/settings/" + section, {
      method: "PATCH", body: { data },
    }),
  reload: () => request<T.SettingsReloadResult>("/settings/reload", { method: "POST" }),
  saveVersion: (comment: string, createdBy: string) =>
    request<T.SettingsSaveResult>("/settings/save-version", {
      method: "POST", body: { comment, created_by: createdBy },
    }),
  rollback: (versionId: number) =>
    request<T.SettingsRollbackResult>("/settings/rollback/" + versionId, { method: "POST" }),
};

/* ==================== Monitoring & Config ==================== */

export const monitoringApi = {
  status: () => request<T.MonitoringStatusResponse>("/monitoring/status"),
};

export const configApi = {
  get: () => request<T.ConfigResponse>("/config"),
};

/* ==================== Organizations ==================== */

export const orgApi = {
  list: () => request<T.OrganizationResponse[]>("/organizations"),
  create: (body: T.OrgCreateRequest) =>
    request<T.OrganizationResponse>("/organizations", { method: "POST", body }),
  detail: (orgId: number) =>
    request<T.OrganizationResponse>("/organizations/" + orgId),
  update: (orgId: number, body: T.OrgUpdateRequest) =>
    request<T.OrganizationResponse>("/organizations/" + orgId, { method: "PATCH", body }),
  delete: (orgId: number) =>
    request<void>("/organizations/" + orgId, { method: "DELETE" }),
  members: (orgId: number) =>
    request<T.OrganizationMemberResponse[]>("/organizations/" + orgId + "/members"),
  addMember: (orgId: number, body: T.OrgAddMemberRequest) =>
    request<T.OrgAddMemberResult>("/organizations/" + orgId + "/members", {
      method: "POST", body,
    }),
  updateMemberRole: (orgId: number, memberId: number, role: string) =>
    request<T.OrgUpdateMemberResult>(
      "/organizations/" + orgId + "/members/" + memberId + "/role",
      { method: "PATCH", body: { role } },
    ),
  removeMember: (orgId: number, memberId: number) =>
    request<void>("/organizations/" + orgId + "/members/" + memberId, { method: "DELETE" }),
  leave: (orgId: number) =>
    request<T.OrgLeaveResult>("/organizations/" + orgId + "/leave", { method: "POST" }),
  invitations: (orgId: number) =>
    request<T.InvitationItem[]>("/organizations/" + orgId + "/invitations"),
  createInvitation: (orgId: number, body: T.InvitationCreateRequest) =>
    request<T.InvitationCreateResult>("/organizations/" + orgId + "/invitations", {
      method: "POST", body,
    }),
  deleteInvitation: (orgId: number, invitationId: number) =>
    request<void>(
      "/organizations/" + orgId + "/invitations/" + invitationId,
      { method: "DELETE" },
    ),
};

/* ==================== Root Cause ==================== */

export const rootCauseApi = {
  history: (params?: {
    limit?: number; offset?: number; severity?: string; trigger_type?: string;
  }) => request<T.RCAResult[]>("/root-cause/history", {
    params: params as Record<string, string | number | undefined>,
  }),
  detail: (analysisId: number) =>
    request<T.RCAResult>("/root-cause/" + analysisId),
  trigger: (body: T.RCATriggerRequest) =>
    request<T.RCAResult>("/root-cause/trigger", { method: "POST", body }),
  feedback: (analysisId: number, body: { feedback: string; note?: string }) =>
    request<T.RCAFeedbackResult>("/root-cause/" + analysisId + "/feedback", {
      method: "POST", body,
    }),
};

/* ==================== Chat With Data ==================== */

/** 流式聊天回调 — 用于 SSE 事件处理 */
export interface ChatStreamCallbacks {
  onToken: (text: string) => void;
  onStatus: (stage: string, message: string) => void;
  onResult: (result: T.ChatAskResponse) => void;
  onError: (message: string) => void;
  onDone: () => void;
}

export const chatApi = {
  ask: (body: { question: string; session_id?: number }) =>
    request<T.ChatAskResponse>("/chat/ask", { method: "POST", body }),
  /** 流式问答 — 使用 fetch + ReadableStream 消费 SSE 端点 */
  askStream: async (
    body: { question: string; session_id?: number },
    callbacks: ChatStreamCallbacks,
    signal?: AbortSignal,
  ) => {
    const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
    const response = await fetch(`${API_BASE}/chat/ask/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${getToken()}`,
      },
      body: JSON.stringify(body),
      signal,
    });

    if (!response.ok) {
      const errorText = await response.text().catch(() => "未知错误");
      callbacks.onError(`HTTP ${response.status}: ${errorText}`);
      return;
    }

    const reader = response.body?.getReader();
    if (!reader) {
      callbacks.onError("响应体不可读");
      return;
    }

    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "";

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            currentEvent = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              switch (currentEvent) {
                case "token":
                  callbacks.onToken(data.text);
                  break;
                case "status":
                  callbacks.onStatus(data.stage, data.message);
                  break;
                case "result":
                  callbacks.onResult(data as T.ChatAskResponse);
                  break;
                case "error":
                  callbacks.onError(data.message || "未知错误");
                  break;
                case "done":
                  callbacks.onDone();
                  break;
              }
            } catch {
              // 跳过无法解析的数据行
            }
          }
        }
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      callbacks.onError(err instanceof Error ? err.message : "流读取错误");
    }
  },
  listSessions: (limit?: number, offset?: number) =>
    request<T.ChatSessionItem[]>("/chat/sessions", { params: { limit, offset } }),
  getSession: (sessionId: number) =>
    request<T.ChatSessionDetail>("/chat/sessions/" + sessionId),
  deleteSession: (sessionId: number) =>
    request<T.ChatDeleteResult>("/chat/sessions/" + sessionId, { method: "DELETE" }),
  suggestions: () => request<T.ChatSuggestionList>("/chat/suggestions"),
  diagnosis: () => request<T.DiagnosisReport>("/chat/diagnosis"),
};

/* ==================== Model Router ==================== */

export const modelRouterApi = {
  score: (body: { prompt_text: string; tool_count: number }) =>
    request<T.ComplexityScoreResponse>("/model-router/score", { method: "POST", body }),
  recommend: (body: { complexity_score: number; thresholds?: Record<string, number> }) =>
    request<T.RecommendModelResponse>("/model-router/recommend", { method: "POST", body }),
  route: (body: {
    session_id: string; prompt_text: string; tool_count: number;
    thresholds?: Record<string, number>;
  }) => request<T.RouteResponse>("/model-router/route", { method: "POST", body }),
  stats: () => request<T.RoutingStatsResponse>("/model-router/stats"),
  log: (limit?: number, sessionId?: string) =>
    request<T.RouterLogEntry[]>("/model-router/log", {
      params: { limit, session_id: sessionId },
    }),
};

/* ==================== Agent ==================== */

export const agentApi = {
  status: () => request<T.AgentStatusResponse>("/agent/status"),
  plans: (params?: { limit?: number; offset?: number; status?: string }) =>
    request<T.AgentPlanList>("/agent/plans", {
      params: params as Record<string, string | number | undefined>,
    }),
  planDetail: (planId: number) =>
    request<T.AgentPlanDetail>("/agent/plans/" + planId),
  history: (params?: { plan_id?: number; limit?: number; offset?: number }) =>
    request<T.AgentExecutionHistory>("/agent/history", {
      params: params as Record<string, string | number | undefined>,
    }),
  stats: () => request<T.AgentStatsResponse>("/agent/stats"),
  analyze: (body: { use_llm: boolean; llm_provider?: string }) =>
    request<T.AgentAnalyzeResult>("/agent/analyze", { method: "POST", body }),
  execute: (planId: number, body: { action_ids: number[]; dry_run: boolean }) =>
    request<T.AgentExecuteResult>("/agent/plans/" + planId + "/execute", {
      method: "POST", body,
    }),
};

/* ==================== Auth 便捷函数 ==================== */

export function login(email: string, password: string) {
  return authApi.login({ email, password });
}

export { ApiError, clearTokens, getToken, setTokens };
