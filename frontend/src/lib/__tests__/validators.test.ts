import { describe, it, expect } from "vitest";
import {
  loginSchema,
  registerSchema,
  budgetSchema,
  projectSchema,
  alertRuleSchema,
  optimizationRuleSchema,
} from "@/lib/form-schemas";

// ============================================================================
// loginSchema
// ============================================================================

describe("loginSchema", () => {
  const validLoginData = {
    username: "testuser",
    password: "123456",
  };

  it("校验正确的登录数据", () => {
    expect(() => loginSchema.parse(validLoginData)).not.toThrow();
  });

  it("拒绝空用户名", () => {
    const result = loginSchema.safeParse({ username: "", password: "123456" });
    expect(result.success).toBe(false);
  });

  it("接受仅空格的用户名（.min(1) 先于 .trim() 执行，空格算字符）", () => {
    const result = loginSchema.safeParse({ username: "   ", password: "123456" });
    expect(result.success).toBe(true);
  });

  it("拒绝短密码（少于 6 位）", () => {
    const result = loginSchema.safeParse({ username: "testuser", password: "12345" });
    expect(result.success).toBe(false);
  });

  it("接受恰好 6 位的密码", () => {
    expect(() =>
      loginSchema.parse({ username: "testuser", password: "123456" })
    ).not.toThrow();
  });
});

// ============================================================================
// registerSchema
// ============================================================================

describe("registerSchema", () => {
  const validRegisterData = {
    username: "newuser",
    email: "user@example.com",
    password: "password123",
    confirmPassword: "password123",
  };

  it("校验正确的注册数据", () => {
    expect(() => registerSchema.parse(validRegisterData)).not.toThrow();
  });

  it("拒绝两次密码不一致", () => {
    const result = registerSchema.safeParse({
      ...validRegisterData,
      confirmPassword: "different",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues[0].path).toContain("confirmPassword");
    }
  });

  it("拒绝短用户名（少于 3 位）", () => {
    const result = registerSchema.safeParse({
      ...validRegisterData,
      username: "ab",
    });
    expect(result.success).toBe(false);
  });

  it("拒绝无效邮箱", () => {
    const result = registerSchema.safeParse({
      ...validRegisterData,
      email: "not-an-email",
    });
    expect(result.success).toBe(false);
  });

  it("拒绝短密码（少于 8 位）", () => {
    const result = registerSchema.safeParse({
      ...validRegisterData,
      password: "1234567",
      confirmPassword: "1234567",
    });
    expect(result.success).toBe(false);
  });

  it("接受恰好 3 位的用户名", () => {
    expect(() =>
      registerSchema.parse({
        ...validRegisterData,
        username: "abc",
      })
    ).not.toThrow();
  });
});

// ============================================================================
// budgetSchema
// ============================================================================

describe("budgetSchema", () => {
  const validBudgetData = {
    name: "Q3 预算",
    amount: 5000,
    period: "monthly" as const,
  };

  it("校验正确的预算数据", () => {
    expect(() => budgetSchema.parse(validBudgetData)).not.toThrow();
  });

  it("拒绝负数金额", () => {
    const result = budgetSchema.safeParse({
      ...validBudgetData,
      amount: -100,
    });
    expect(result.success).toBe(false);
  });

  it("拒绝零金额", () => {
    const result = budgetSchema.safeParse({
      ...validBudgetData,
      amount: 0,
    });
    expect(result.success).toBe(false);
  });

  it("拒绝无效的周期值", () => {
    const result = budgetSchema.safeParse({
      ...validBudgetData,
      period: "annually",
    });
    expect(result.success).toBe(false);
  });

  it("应用默认值（notify_email=false, threshold_percent=80）", () => {
    const result = budgetSchema.parse(validBudgetData);
    expect(result.notify_email).toBe(false);
    expect(result.notify_slack).toBe(false);
    expect(result.threshold_percent).toBe(80);
  });

  it("接受所有有效周期值", () => {
    const periods = ["daily", "weekly", "monthly", "quarterly", "yearly"] as const;
    for (const period of periods) {
      expect(() => budgetSchema.parse({ ...validBudgetData, period })).not.toThrow();
    }
  });

  it("拒绝超长名称（超过 100 字）", () => {
    const result = budgetSchema.safeParse({
      ...validBudgetData,
      name: "A".repeat(101),
    });
    expect(result.success).toBe(false);
  });

  it("拒绝空名称", () => {
    const result = budgetSchema.safeParse({
      ...validBudgetData,
      name: "",
    });
    expect(result.success).toBe(false);
  });
});

// ============================================================================
// projectSchema
// ============================================================================

describe("projectSchema", () => {
  it("校验最小字段的正确项目数据", () => {
    expect(() => projectSchema.parse({ name: "新项目" })).not.toThrow();
  });

  it("校验完整字段的正确项目数据", () => {
    expect(() =>
      projectSchema.parse({
        name: "新项目",
        description: "这是一个测试项目",
        workspace_path: "/home/user/projects/test",
        budget_id: "budget-001",
      })
    ).not.toThrow();
  });

  it("拒绝空名称", () => {
    const result = projectSchema.safeParse({ name: "" });
    expect(result.success).toBe(false);
  });

  it("接受仅空格的名称（.min(1) 先于 .trim() 执行）", () => {
    const result = projectSchema.safeParse({ name: "   " });
    expect(result.success).toBe(true);
  });

  it("拒绝超长描述（超过 500 字）", () => {
    const result = projectSchema.safeParse({
      name: "项目",
      description: "A".repeat(501),
    });
    expect(result.success).toBe(false);
  });

  it("接受无描述的合法项目", () => {
    expect(() => projectSchema.parse({ name: "仅名称项目" })).not.toThrow();
  });
});

// ============================================================================
// alertRuleSchema
// ============================================================================

describe("alertRuleSchema", () => {
  const validAlertRuleData = {
    name: "预算告警",
    type: "budget_threshold" as const,
    threshold: 80,
  };

  it("校验正确的告警规则数据", () => {
    expect(() => alertRuleSchema.parse(validAlertRuleData)).not.toThrow();
  });

  it("应用默认值（enabled=true, channel='email'）", () => {
    const result = alertRuleSchema.parse(validAlertRuleData);
    expect(result.enabled).toBe(true);
    expect(result.channel).toBe("email");
  });

  it("接受所有有效的告警类型", () => {
    const types = ["budget_threshold", "cost_spike", "anomaly", "custom"] as const;
    for (const type of types) {
      expect(() =>
        alertRuleSchema.parse({ ...validAlertRuleData, type })
      ).not.toThrow();
    }
  });

  it("接受所有有效的通知渠道", () => {
    const channels = ["email", "slack", "both"] as const;
    for (const channel of channels) {
      expect(() =>
        alertRuleSchema.parse({ ...validAlertRuleData, channel })
      ).not.toThrow();
    }
  });

  it("拒绝无效的告警类型", () => {
    const result = alertRuleSchema.safeParse({
      ...validAlertRuleData,
      type: "unknown_type",
    });
    expect(result.success).toBe(false);
  });

  it("拒绝无效的通知渠道", () => {
    const result = alertRuleSchema.safeParse({
      ...validAlertRuleData,
      channel: "wechat",
    });
    expect(result.success).toBe(false);
  });

  it("拒绝负数阈值", () => {
    const result = alertRuleSchema.safeParse({
      ...validAlertRuleData,
      threshold: -1,
    });
    expect(result.success).toBe(false);
  });

  it("拒绝空名称", () => {
    const result = alertRuleSchema.safeParse({
      ...validAlertRuleData,
      name: "",
    });
    expect(result.success).toBe(false);
  });
});

// ============================================================================
// optimizationRuleSchema
// ============================================================================

describe("optimizationRuleSchema", () => {
  const validOptimizationRuleData = {
    name: "限制大模型使用",
    sql_condition: "model LIKE '%gpt-4%'",
    action: "alert" as const,
  };

  it("校验正确的优化规则数据", () => {
    expect(() =>
      optimizationRuleSchema.parse(validOptimizationRuleData)
    ).not.toThrow();
  });

  it("应用默认值（enabled=true, priority=50）", () => {
    const result = optimizationRuleSchema.parse(validOptimizationRuleData);
    expect(result.enabled).toBe(true);
    expect(result.priority).toBe(50);
  });

  it("拒绝空的 sql_condition", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      sql_condition: "",
    });
    expect(result.success).toBe(false);
  });

  it("接受仅空格的 sql_condition（.min(1) 先于 .trim() 执行）", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      sql_condition: "   ",
    });
    expect(result.success).toBe(true);
  });

  it("拒绝无效的 action", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      action: "delete",
    });
    expect(result.success).toBe(false);
  });

  it("接受所有有效的 action 值", () => {
    const actions = ["alert", "block", "suggest", "auto_apply"] as const;
    for (const action of actions) {
      expect(() =>
        optimizationRuleSchema.parse({ ...validOptimizationRuleData, action })
      ).not.toThrow();
    }
  });

  it("拒绝超出范围的优先级（小于 1）", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      priority: 0,
    });
    expect(result.success).toBe(false);
  });

  it("拒绝超出范围的优先级（大于 100）", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      priority: 101,
    });
    expect(result.success).toBe(false);
  });

  it("拒绝空名称", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      name: "",
    });
    expect(result.success).toBe(false);
  });

  it("接受超长描述（恰好 500 字）", () => {
    expect(() =>
      optimizationRuleSchema.parse({
        ...validOptimizationRuleData,
        description: "A".repeat(500),
      })
    ).not.toThrow();
  });

  it("拒绝超长描述（超过 500 字）", () => {
    const result = optimizationRuleSchema.safeParse({
      ...validOptimizationRuleData,
      description: "A".repeat(501),
    });
    expect(result.success).toBe(false);
  });
});
