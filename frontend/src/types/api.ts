/** 通用分页响应 */
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

/** 通用消息响应 */
export interface MessageResponse {
  detail: string;
}

/* ==================== 认证 ==================== */

export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
  password_confirm: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface UserResponse {
  id: number;
  email: string;
  username: string;
  is_superuser: boolean;
  last_login: string | null;
  created_at: string;
}

/* ==================== 概览 (Overview) ==================== */

export interface OverviewResponse {
  total_cost_rmb: number;
  total_sessions: number;
  total_tokens: number;
  avg_tokens_per_rmb: number;
  cache_hit_rate: number;
}

export interface DailyTrendItem {
  date: string;
  sessions: number;
  input_tokens: number;
  output_tokens: number;
  total_cost: number;
  api_cost: number;
  local_cost: number;
  model: string;
  optimization_savings: number;
  avg_tokens_per_session: number;
}

/* ==================== 会话 (Sessions) ==================== */

export interface SessionItem {
  session_id: string;
  project: string;
  model: string;
  started_at: string;
  ended_at: string | null;
  status: string;
  cwd: string;
  input_tokens: number;
  output_tokens: number;
  total_cost: number;
  api_cost: number;
  local_cost: number;
  duration_min: number;
  tool_calls: number;
  tokens_per_rmb: number;
}

export interface ToolEventItem {
  name: string;
  input_size: number;
  result_size: number;
  est_input_tokens: number;
  est_result_tokens: number;
  timestamp: string;
}

export interface SessionDetail extends SessionItem {
  cache_hit_tokens: number;
  tool_events: ToolEventItem[];
}

export type PaginatedSessions = PaginatedResponse<SessionItem>;

/* ==================== 项目 (Projects) ==================== */

export interface ProjectItem {
  project: string;
  path: string;
  first_session: string;
  last_session: string;
  sessions: number;
  total_cost: number;
  cost_saved: number;
}

export interface ProjectCreate {
  project: string;
  path: string;
}

export interface ProjectUpdate {
  project?: string;
  path?: string;
}

/* ==================== 预算 (Budgets) ==================== */

export interface BudgetItem {
  id: number;
  name: string;
  project_name: string;
  monthly_limit_rmb: number;
  warning_pct: number;
  critical_pct: number;
  current_spend_rmb: number;
  period_start: string;
  period_end: string;
  enabled: boolean;
  notification_channels: string;
  last_alerted_at: string | null;
  last_alert_level: string | null;
  spend_pct: number;
  status: string;
  days_elapsed?: number;
  days_remaining?: number;
}

export interface BudgetDetail extends BudgetItem {
  daily_burn: number;
  projected_monthly: number;
  days_elapsed: number;
  days_remaining: number;
  ideal_daily_burn: number;
  burn_status: string;
}

export interface BudgetCreate {
  name: string;
  project_name: string;
  monthly_limit: number;
  warning_pct?: number;
  critical_pct?: number;
  enabled?: boolean;
  notification_channels?: string;
}

export interface BudgetUpdate {
  name?: string;
  project_name?: string;
  monthly_limit?: number;
  warning_pct?: number;
  critical_pct?: number;
  enabled?: boolean;
  notification_channels?: string;
}

/* ==================== 告警 (Alerts) ==================== */

export interface AlertItem {
  id: number;
  budget_id: number;
  budget_name: string;
  alert_level: string;
  alert_title: string;
  alert_message: string;
  channels_used: string;
  current_spend: number;
  monthly_limit: number;
  spend_pct: number;
  triggered_at: string;
}

export interface AlertCheckResult {
  budgets: BudgetThresholdResult[];
  spikes: SpikeResult[];
}

export interface BudgetThresholdResult {
  budget_name: string;
  status: string;
  spend_pct: number;
  current_spend: number;
  monthly_limit: number;
}

export interface SpikeResult {
  budget_name: string;
  today_cost: number;
  avg_daily_cost: number;
  spike_ratio: number;
}

/* ==================== 模型 (Models) ==================== */

export interface ModelDistributionItem {
  model: string;
  count: number;
  total_cost: number;
}

/* ==================== 优化规则 (Optimization) ==================== */

export interface RuleItem {
  id: number;
  name: string;
  type: string;
  threshold: number;
  suggestion: string;
  severity: string;
  enabled: boolean;
  last_triggered: string | null;
}

export interface RuleCreate {
  rule_name: string;
  rule_type: string;
  condition_sql: string;
  threshold: number;
  suggestion: string;
  severity: string;
}

export interface RuleUpdate {
  rule_name?: string;
  rule_type?: string;
  condition_sql?: string;
  threshold?: number;
  suggestion?: string;
  severity?: string;
  enabled?: boolean;
}

export interface RuleTemplate {
  name: string;
  description: string;
  rule_type: string;
  condition_sql: string;
  threshold: number;
  suggestion: string;
  severity: string;
}

export interface RuleTestResult {
  valid: boolean;
  error: string | null;
  findings: Record<string, unknown>[];
  total_violations: number;
}

export interface OptimizationLogItem {
  id: number;
  rule_name: string;
  severity: string;
  session_id: string;
  pattern: string;
  pattern_key?: string | null;
  pattern_params?: Record<string, string | number> | null;
  affected_tokens: number;
  savings_rmb: number;
  was_applied: boolean;
  created_at: string;
}

/* ==================== 高级分析 (Analytics) ==================== */

export interface AttributionItem {
  dimension_key: string;
  dimension_type: string;
  session_count: number;
  total_cost_rmb: number;
  pct_of_total: number;
  sub_items: AttributionSubItem[];
}

export interface AttributionSubItem {
  key: string;
  value: string;
}

export interface PeriodComparison {
  group_key: string;
  current_period_value: number;
  previous_period_value: number;
  absolute_change: number;
  percentage_change: number;
  direction: string;
}

export interface ForecastPoint {
  day_offset: number;
  date: string;
  predicted_cost: number;
  /** 可为 null（后端 float | None） */
  ci_lower: number | null;
  /** 可为 null（后端 float | None） */
  ci_upper: number | null;
  method: string;
}

export interface ForecastResponse {
  method: string;
  forecast_days: number;
  data_points_used: number;
  /** 可为 null（后端 str | None） */
  last_historical_date: string | null;
  predictions: ForecastPoint[];
}

export interface AnomalyResult {
  session_id?: string | null;
  date?: string | null;
  metric: string;
  value: number;
  score: number;
  mean: number;
  method: string;
  severity: string;
  cost_rmb?: number | null;
  tokens?: number | null;
  anomaly_type?: string | null;
  daily_type?: string | null;
  spike_date?: string | null;
  drop_date?: string | null;
  contributors?: AnomalyContributor[];
}

export interface AnomalyContributor {
  project: string;
  model: string;
  cost: number;
  session_count: number;
  percentage: number;
}

/* ==================== 设置 (Settings) ==================== */

export interface FullConfigResponse {
  env: string;
  config: Record<string, unknown>;
  config_hash: string;
  loaded_at: string;
}

export interface SettingsHistoryItem {
  id: number;
  env: string;
  config_hash: string;
  created_at: string;
  created_by: string;
  comment: string;
}

export interface SettingsHistoryResponse {
  versions: SettingsHistoryItem[];
  total: number;
}

export interface SettingsSection {
  section: string;
  data: Record<string, unknown>;
  hash: string;
}

export interface SettingsSectionSaveResponse {
  section: string;
  success: boolean;
  config_hash: string;
  message: string;
}

export interface SettingsReloadResult {
  success: boolean;
  config_hash: string;
  changes_detected: boolean;
  sections_changed: string[];
  message: string;
}

export interface SettingsSaveResult {
  version_id: number;
  config_hash: string;
  message: string;
}

export interface SettingsRollbackResult {
  success: boolean;
  version_id: number;
  previous_hash: string;
  current_hash: string;
  sections_changed: string[];
  message: string;
}

/* ==================== 组织 (Organizations) ==================== */

export interface OrganizationResponse {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  member_count: number;
  project_count: number;
  role: string;
  created_at: string;
  updated_at: string;
}

export interface OrganizationMemberResponse {
  id: number;
  user_id: number;
  email: string;
  username: string;
  role: string;
  joined_at: string;
  invited_by_email: string | null;
}

/* ==================== AI Agent ==================== */

export interface AgentStatusResponse {
  status: string;
  current_plan_id: number | null;
  last_error: string | null;
}

export interface AgentStatsResponse {
  total_executions: number;
  completed_count: number;
  pending_count: number;
  total_savings_achieved_rmb: number;
}

/* ==================== Root Cause Analysis ==================== */

export interface RCATriggerRequest {
  session_ids: string[];
  anomaly_data?: unknown;
  use_llm: boolean;
  llm_provider: string;
}

export interface RCAResult {
  id: number;
  session_ids: string[];
  trigger_type: string;
  severity: string;
  confidence_score: number;
  primary_cause: string;
  root_cause_description: string;
  contributing_factors: unknown;
  patterns_matched: unknown;
  recommendations: unknown;
  total_cost_impact_rmb: number;
  llm_used: boolean;
  llm_provider: string | null;
  llm_summary: string | null;
  feedback: string | null;
  feedback_note: string | null;
  created_at: string;
}

/* ==================== 监控 (Monitoring) ==================== */

export interface MonitoringStatusResponse {
  database: { status: string };
  prometheus: { status: string; enabled: boolean };
  sentry: { status: string; enabled: boolean };
  grafana: { status: string; enabled: boolean };
}

/* ==================== Model Router ==================== */

export interface ComplexityScoreResponse {
  complexity_score: number;
  length_factor: number;
  tool_factor: number;
  estimated_tokens: number;
  tool_count: number;
}

export interface RecommendModelResponse {
  model: string;
  reason: string;
  complexity_score: number;
}

export interface RouteResponse {
  model: string;
  complexity_score: number;
  reason: string;
  logged: boolean;
}

export interface RouterByModelItem {
  model: string;
  count: number;
  actual_cost: number;
  saved_vs_pro: number;
}

export interface RoutingStatsResponse {
  total_routing_decisions: number;
  by_model: RouterByModelItem[];
  potential_savings_rmb: number;
}

export interface RouterLogEntry {
  id: number;
  session_id: string | null;
  prompt_snippet: string | null;
  prompt_length: number | null;
  complexity_score: number | null;
  selected_model: string | null;
  decision_reason: string | null;
  would_have_cost_rmb_if_v4: number | null;
  actual_estimated_cost_rmb: number | null;
  routed_at: string | null;
}

/* ==================== Chat With Data ==================== */

export interface ChartConfig {
  chart_type: string;
  title: string;
  x_key: string;
  y_key: string;
  data: Array<Record<string, unknown>>;
}

export interface ChatAskResponse {
  session_id: number;
  message_id: number;
  answer: string;
  sql_query: string | null;
  data: Array<Record<string, unknown>>;
  chart_config: ChartConfig | null;
}

export interface ChatSessionItem {
  id: number;
  title: string;
  message_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface ChatMessageItem {
  id: number;
  session_id: number;
  role: string;
  content: string;
  sql_query: string | null;
  chart_config: string | null;
  created_at: string | null;
}

export interface ChatSessionDetail {
  id: number;
  title: string;
  message_count: number;
  created_at: string | null;
  updated_at: string | null;
  messages: ChatMessageItem[];
}

export interface ChatSuggestion {
  text: string;
  category: string;
}

export interface ChatSuggestionList {
  suggestions: ChatSuggestion[];
}

export interface ChatDeleteResult {
  detail: string;
}

export interface DiagnosisFinding {
  type: "anomaly" | "model_optimization" | "budget" | "trend";
  severity: "critical" | "warning" | "info";
  title: string;
  description: string;
  estimated_savings_rmb: number;
  follow_up_question: string;
  details: Record<string, unknown>;
}

export interface DiagnosisReport {
  findings: DiagnosisFinding[];
  summary: {
    text: string;
    counts: { critical: number; warning: number; info: number };
    total_potential_savings_rmb: number;
  };
  generated_at: string;
}

/* ==================== Optimization 补充 ==================== */

export interface OptimizationSavingsItem {
  rule_type: string;
  trigger_count: number;
  total_tokens: number;
  total_savings: number;
}

export interface AutoApplySummary {
  total: number;
  applied: number;
  unapplied: number;
  applied_savings: number;
  pending_savings: number;
  apply_pct: number;
}

export interface AutoApplyCandidate {
  log_id: number;
  rule_name: string;
  severity: string;
  session_id: string;
  detected_pattern: string;
  potential_savings_rmb: number;
  confidence: number;
}

export interface AutoApplyResult {
  applied_count: number;
  total_savings_applied: number;
  applied_ids: number[];
  candidates_count: number;
  dry_run?: boolean;
  potential_savings_rmb?: number;
  candidates?: AutoApplyCandidate[];
}

export interface MarkAppliedResult {
  id: number;
  applied: boolean;
}

export interface ExecuteResult {
  log_id: number | null;
  action_id: number | null;
  action_type: string;
  rule_name: string;
  status: string;
  preview: string;
  savings_rmb: number;
  dry_run: boolean;
  reason: string | null;
}

export interface BatchExecuteRequest {
  log_ids: number[];
  dry_run: boolean;
}

export interface BatchExecuteResult {
  executed: number;
  skipped: number;
  total_actions: number;
  results: ExecuteResult[];
  total_savings_rmb: number;
  dry_run: boolean;
}

export interface OptimizationActionItem {
  id: number;
  log_id: number;
  rule_id: number;
  rule_name: string;
  action_type: string;
  action_params: Record<string, unknown>;
  status: string;
  result_summary: string;
  savings_achieved_rmb: number;
  detected_pattern: string;
  created_at: string;
  applied_at: string | null;
}

export interface RevertResult {
  action_id: number;
  status: string;
  log_id: number | null;
}

/* ==================== Analysis 补充 ==================== */

export interface RecommendationItem {
  category: string;
  title: string;
  title_key?: string;
  description: string;
  pattern_key?: string;
  pattern_params?: Record<string, string | number>;
  potential_savings: number;
  priority: string;
  actionable?: boolean;
  session_id?: string;
}

export interface SavingsPotential {
  total_potential_savings: number;
  by_category: Record<string, number>;
  recommendation_count: number;
}

export interface CostTrendResult {
  direction: string;
  daily_slope_rmb: number;
  volatility: number;
  data_points: Array<{ date: string; cost: number }>;
  data_count: number;
  total_cost_in_window: number;
  avg_daily_cost: number;
  insufficient_data?: boolean;
}

export interface MonthlyProjection {
  projected_monthly_rmb: number;
  confidence_low: number;
  confidence_high: number;
  avg_daily_cost: number;
  insufficient_data?: boolean;
  trend_direction?: string;
}

export interface ProjectTrendItem {
  project: string;
  total_cost: number;
  sessions: number;
  cost_share: number;
  cost_saved: number;
  trend?: string;
  current_cost?: number;
  previous_cost?: number;
  change_pct?: number;
}

export interface SavingsSummary {
  total_spend_rmb: number;
  total_potential_savings_rmb: number;
  total_applied_savings_rmb: number;
  savings_rate: number;
}

export interface SavingsTrendItem {
  date: string;
  daily_savings: number;
  cumulative_savings: number;
}

export interface AnomalyItem {
  session_id: string;
  metric: string;
  value: number;
  score: number;
  severity: string;
}

/** 后端 /analysis/anomalies 返回的按类别分组结构 */
export interface AnomaliesByCategory {
  cost_anomalies?: AnomalyItem[];
  token_anomalies?: AnomalyItem[];
  tool_anomalies?: AnomalyItem[];
}

export interface AnalysisCycleResult {
  anomalies_found: number;
  rules_triggered: number;
  total_savings_identified: number;
}

/* ==================== Analytics 补充 ==================== */

export interface ForecastBacktestResult {
  method: string;
  /** 可为 null（无历史数据时） */
  mape: number | null;
  /** 可为 null（无历史数据时） */
  rmse: number | null;
  holdout_days: number;
}

export interface AnomalySummaryResult {
  method: string;
  total_anomalies: number;
  unique_sessions?: number;
  by_severity: Record<string, number>;
  by_metric?: Record<string, number>;
  by_type?: Record<string, number>;
  has_severe_anomalies?: boolean;
  baseline?: {
    weekday: number;
    weekend: number;
    overall: number;
  };
  spike_pattern?: {
    detected: boolean;
    spike_date: string;
    drop_date: string;
    spike_cost: number;
    drop_cost: number;
    spike_ratio: number;
    drop_ratio: number;
    severity: string;
    contributors?: AnomalyContributor[];
  };
  insufficient_data?: boolean;
}

export interface AnomalyDashboardSummary {
  has_anomalies: boolean;
  has_severe_anomalies: boolean;
  total_count: number;
  display_anomalies: AnomalyDisplayItem[];
  session_anomaly_count: number;
  daily_anomaly_count: number;
  summary: string;
}

export interface AnomalyDisplayItem {
  type: string;
  title: string;
  description: string;
  severity: string;
  date: string;
  contributors: AnomalyContributor[];
}

/* ==================== Settings types now defined in Settings section above ==================== */

/* ==================== Config ==================== */

export interface ConfigResponse {
  [key: string]: unknown;
}

/* ==================== Organizations 补充 ==================== */

export interface OrgCreateRequest {
  name: string;
  slug?: string;
  description?: string;
}

export interface OrgUpdateRequest {
  name?: string;
  description?: string;
  is_active?: boolean;
}

export interface OrgAddMemberRequest {
  email: string;
  role?: string;
}

export interface OrgAddMemberResult {
  member_id: number;
  email: string;
  role: string;
}

export interface OrgUpdateMemberResult {
  member_id: number;
  role: string;
}

export interface OrgLeaveResult {
  status: string;
}

export interface InvitationItem {
  id: number;
  email: string;
  role: string;
  status: string;
  expires_at: string;
  created_at: string;
}

export interface InvitationCreateRequest {
  email: string;
  role?: string;
}

export interface InvitationCreateResult {
  id: number;
  email: string;
  role: string;
  invite_url: string;
}

/* ==================== Root Cause 补充 ==================== */

export interface RCAFeedbackResult {
  id: number;
  feedback: string;
  note: string | null;
}

/* ==================== Agent 补充 ==================== */

export interface AgentPlanList {
  plans: AgentPlanItem[];
  total: number;
}

export interface AgentPlanItem {
  id: number;
  title: string;
  status: string;
  total_savings_estimate_rmb: number;
  action_count: number;
  created_at: string;
}

export interface AgentPlanDetail {
  id: number;
  title: string;
  description: string;
  status: string;
  actions: AgentAction[];
  total_savings_estimate_rmb: number;
  created_at: string;
}

export interface AgentAction {
  id: number;
  rule_name: string;
  description: string;
  estimated_savings_rmb: number;
}

export interface AgentExecutionHistory {
  executions: AgentExecutionItem[];
  total: number;
}

export interface AgentExecutionItem {
  id: number;
  plan_id: number;
  status: string;
  actions_executed: number;
  savings_achieved_rmb: number;
  executed_at: string;
}

export interface AgentAnalyzeResult {
  bottlenecks: Array<{
    category: string;
    severity: string;
    title: string;
    description: string;
    estimated_monthly_impact_rmb: number;
    evidence: string;
    suggestion: string;
  }>;
  metrics_summary: {
    table_row_counts: Record<string, number>;
    avg_cache_hit_rate: number;
    model_count: number;
    tool_types: number;
    rule_findings_count: number;
    anomaly_count: number;
  };
  llm_used: boolean;
  llm_provider: string | null;
}

export interface AgentExecuteResult {
  plan_id: number;
  actions_executed: number;
  total_savings_rmb: number;
  details: Array<{ action_id: number; status: string; savings_rmb: number }>;
}
