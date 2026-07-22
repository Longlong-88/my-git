/** Zod 校验模版 — 全站表单共用 Schema 定义。

设计原则:
    - 每个表单一个 Schema，导出 type 供组件使用
    - 错误消息支持 i18n (通过 key，实际翻译在组件层处理)
    - 所有 Schema 允许在组件中通过 .extend() 定制
*/

import { z } from "zod";

// ── 通用 ─────────────────────────────────────────────────────────────────────

/** 非空字符串 (去除前后空格) */
const nonEmptyString = z.string().min(1, "此项为必填").trim();

/** 可选字符串 */
const optionalString = z.string().trim().optional();

/** Email */
const email = z.string().email("请输入有效的邮箱地址");

// ── 认证 ─────────────────────────────────────────────────────────────────────

export const loginSchema = z.object({
  username: nonEmptyString,
  password: z.string().min(6, "密码至少 6 位"),
});

export type LoginFormData = z.infer<typeof loginSchema>;

export const registerSchema = z.object({
  username: z.string().min(3, "用户名至少 3 位").max(50, "用户名最多 50 位"),
  email: email,
  password: z.string().min(8, "密码至少 8 位").max(100),
  confirmPassword: z.string(),
}).refine((data) => data.password === data.confirmPassword, {
  message: "两次输入的密码不一致",
  path: ["confirmPassword"],
});

export type RegisterFormData = z.infer<typeof registerSchema>;

// ── 预算 ─────────────────────────────────────────────────────────────────────

export const budgetSchema = z.object({
  name: nonEmptyString.max(100, "名称最多 100 字"),
  amount: z.number().positive("金额必须大于 0").max(999999, "金额不能超过 999,999"),
  period: z.enum(["daily", "weekly", "monthly", "quarterly", "yearly"]),
  model_filter: optionalString,
  project_filter: optionalString,
  notify_email: z.boolean().default(false),
  notify_slack: z.boolean().default(false),
  threshold_percent: z.number().min(50).max(100).default(80),
});

export type BudgetFormData = z.infer<typeof budgetSchema>;

// ── 项目 ─────────────────────────────────────────────────────────────────────

export const projectSchema = z.object({
  name: nonEmptyString.max(100, "项目名称最多 100 字"),
  description: z.string().max(500, "描述最多 500 字").optional(),
  workspace_path: optionalString,
  budget_id: optionalString,
});

export type ProjectFormData = z.infer<typeof projectSchema>;

// ── 告警规则 ─────────────────────────────────────────────────────────────────

export const alertRuleSchema = z.object({
  name: nonEmptyString.max(100),
  type: z.enum(["budget_threshold", "cost_spike", "anomaly", "custom"]),
  threshold: z.number().positive(),
  enabled: z.boolean().default(true),
  channel: z.enum(["email", "slack", "both"]).default("email"),
});

export type AlertRuleFormData = z.infer<typeof alertRuleSchema>;

// ── 优化规则 ─────────────────────────────────────────────────────────────────

export const optimizationRuleSchema = z.object({
  name: nonEmptyString.max(100),
  description: z.string().max(500).optional(),
  sql_condition: z.string().min(1, "SQL 条件不能为空"),
  action: z.enum(["alert", "block", "suggest", "auto_apply"]),
  enabled: z.boolean().default(true),
  priority: z.number().min(1).max(100).default(50),
});

export type OptimizationRuleFormData = z.infer<typeof optimizationRuleSchema>;

// ── 设置 ─────────────────────────────────────────────────────────────────────

export const saveVersionSchema = z.object({
  comment: z.string().min(1, "请输入版本说明").max(500, "说明最多 500 字"),
  creator: z.string().min(1, "请输入创建者").max(100).default("admin"),
});

export type SaveVersionFormData = z.infer<typeof saveVersionSchema>;

// ── 组织 ─────────────────────────────────────────────────────────────────────

export const organizationSchema = z.object({
  name: nonEmptyString.max(100, "组织名称最多 100 字"),
  slug: z.string().min(2).max(50).regex(/^[a-z0-9-]+$/, "仅允许小写字母、数字和连字符"),
  description: z.string().max(500).optional(),
});

export type OrganizationFormData = z.infer<typeof organizationSchema>;

// ── 订阅计划 ─────────────────────────────────────────────────────────────────

export const subscriptionPlanSchema = z.object({
  name: nonEmptyString.max(100),
  tier: z.enum(["free", "pro", "enterprise"]),
  price_monthly: z.number().min(0),
  price_yearly: z.number().min(0),
  max_sessions: z.number().int().positive().optional(),
  max_tokens: z.number().int().positive().optional(),
  features: z.array(z.string()).default([]),
});

export type SubscriptionPlanFormData = z.infer<typeof subscriptionPlanSchema>;

// ── License Key ──────────────────────────────────────────────────────────────

export const licenseKeySchema = z.object({
  plan_id: nonEmptyString,
  max_users: z.number().int().positive(),
  expires_at: z.string().optional(),  // ISO date string
  notes: z.string().max(500).optional(),
});

export type LicenseKeyFormData = z.infer<typeof licenseKeySchema>;
