import { test, expect } from "@playwright/test";
import path from "path";
import fs from "fs";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

/**
 * Visual Regression Tests — 视觉回归测试基线
 *
 * 使用 Playwright 内置截图对比功能，无需第三方服务。
 * 首次运行生成基线截图，后续运行与基线对比。
 *
 * 基线目录: frontend/e2e/screenshots/baseline/
 * 差异目录: frontend/e2e/screenshots/diffs/ (仅在 CI 中生成)
 *
 * 运行:
 *   npm run test:e2e -- --grep "visual"          # 仅视觉回归测试
 *   npm run test:e2e -- --update-snapshots       # 更新基线截图
 */

const BASELINE_DIR = path.join(__dirname, "screenshots", "baseline");
const PAGES_TO_SNAPSHOT = [
  { path: "/", name: "dashboard-overview" },
  { path: "/sessions", name: "sessions-list" },
  { path: "/projects", name: "projects-list" },
  { path: "/budgets", name: "budgets-list" },
  { path: "/analysis", name: "analysis-page" },
  { path: "/analytics", name: "analytics-page" },
  { path: "/optimization", name: "optimization-page" },
  { path: "/routing", name: "routing-page" },
  { path: "/chat", name: "chat-page" },
  { path: "/settings", name: "settings-page" },
  { path: "/insights", name: "insights-page" },
  { path: "/reports", name: "reports-page" },
  { path: "/alerts", name: "alerts-page" },
  { path: "/rules", name: "rules-page" },
  { path: "/models", name: "models-page" },
  { path: "/forecast", name: "forecast-page" },
  { path: "/subscription", name: "subscription-page" },
  { path: "/login", name: "login-page" },
];

// ══════════════════════════════════════════════════════════════════════════════
// Full-page visual snapshots — 全页视觉截图
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Visual Regression — Full Page", () => {
  // Ensure baseline directory exists
  test.beforeAll(() => {
    if (!fs.existsSync(BASELINE_DIR)) {
      fs.mkdirSync(BASELINE_DIR, { recursive: true });
    }
  });

  for (const { path: pagePath, name } of PAGES_TO_SNAPSHOT) {
    test(`page snapshot: ${name} (${pagePath})`, async ({ page }) => {
      await page.goto(pagePath);

      // Wait for content to render (no spinners/skeletons visible)
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(1_000);

      // Take full-page screenshot
      await expect(page).toHaveScreenshot(`${name}.png`, {
        fullPage: true,
        maxDiffPixels: 500, // Allow up to 500 pixels to differ (anti-aliasing, etc.)
        threshold: 0.02,    // 2% pixel difference threshold
      });
    });
  }
});

// ══════════════════════════════════════════════════════════════════════════════
// Component-level visual snapshots — 组件级截图
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Visual Regression — Components", () => {
  test("KPI stat cards on dashboard", async ({ page }) => {
    await page.goto("/");
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(1_000);

    const cards = page.getByTestId("kpi-total-cost");
    if (await cards.isVisible({ timeout: 5_000 }).catch(() => false)) {
      // Screenshot just the KPI card area
      const cardArea = page.locator('[data-testid^="kpi-"]').first();
      await expect(cardArea).toHaveScreenshot("component-kpi-cards.png", {
        maxDiffPixels: 200,
        threshold: 0.02,
      });
    }
  });

  test("sidebar navigation", async ({ page }) => {
    await page.goto("/");
    await page.waitForLoadState("networkidle");

    const nav = page.locator("nav");
    if (await nav.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await expect(nav).toHaveScreenshot("component-sidebar.png", {
        maxDiffPixels: 300,
        threshold: 0.03,
      });
    }
  });

  test("glass modal dialog", async ({ page }) => {
    await page.goto("/budgets");
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(1_000);

    // Try to open a modal
    const createBtn = page.getByRole("button").filter({
      hasText: /\+|new|create|新建|新增/i,
    });

    if (await createBtn.first().isVisible({ timeout: 3_000 }).catch(() => false)) {
      await createBtn.first().click();
      await page.waitForTimeout(500);

      const dialog = page.locator("[role='dialog']");
      if (await dialog.isVisible({ timeout: 3_000 }).catch(() => false)) {
        await expect(dialog).toHaveScreenshot("component-glass-modal.png", {
          maxDiffPixels: 300,
          threshold: 0.03,
        });
      }
    }
  });

  test("data table with rows", async ({ page }) => {
    await page.goto("/sessions");
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(2_000);

    const table = page.getByTestId("sessions-table");
    if (await table.isVisible({ timeout: 8_000 }).catch(() => false)) {
      await expect(table).toHaveScreenshot("component-data-table.png", {
        maxDiffPixels: 500,
        threshold: 0.03,
      });
    }
  });

  test("chart container", async ({ page }) => {
    await page.goto("/analysis");
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(2_000);

    // Look for chart containers (Recharts SVG)
    const chart = page.locator(".recharts-wrapper, .chart-container, [data-testid*='chart']").first();
    if (await chart.isVisible({ timeout: 8_000 }).catch(() => false)) {
      await expect(chart).toHaveScreenshot("component-chart.png", {
        maxDiffPixels: 400,
        threshold: 0.04, // Charts have minor rendering differences
      });
    }
  });

  test("toast notification", async ({ page }) => {
    await page.goto("/settings");
    await page.waitForLoadState("networkidle");

    // Toast may appear on settings save
    const toast = page.locator('[role="status"], [data-testid*="toast"], .toast').first();
    if (await toast.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await expect(toast).toHaveScreenshot("component-toast.png", {
        maxDiffPixels: 150,
        threshold: 0.02,
      });
    }
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Theme visual regression — 主题视觉回归
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Visual Regression — Light Theme", () => {
  test("dashboard in light mode", async ({ page }) => {
    // Ensure light mode
    await page.goto("/");
    await page.evaluate(() => {
      document.documentElement.classList.remove("dark");
      localStorage.setItem("theme", "light");
    });
    await page.waitForTimeout(500);

    await expect(page).toHaveScreenshot("theme-light-dashboard.png", {
      fullPage: true,
      maxDiffPixels: 500,
      threshold: 0.02,
    });
  });
});

test.describe("Visual Regression — Dark Theme", () => {
  test("dashboard in dark mode", async ({ page }) => {
    // Switch to dark mode
    await page.goto("/");
    await page.evaluate(() => {
      document.documentElement.classList.add("dark");
      localStorage.setItem("theme", "dark");
    });
    await page.waitForTimeout(500);

    await expect(page).toHaveScreenshot("theme-dark-dashboard.png", {
      fullPage: true,
      maxDiffPixels: 500,
      threshold: 0.02,
    });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Responsive layout snapshots — 响应式布局截图
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Visual Regression — Responsive", () => {
  const viewports = [
    { width: 1920, height: 1080, name: "desktop-1920" },
    { width: 1440, height: 900, name: "laptop-1440" },
    { width: 768, height: 1024, name: "tablet-768" },
    { width: 480, height: 880, name: "mobile-480" },
  ];

  for (const vp of viewports) {
    test(`dashboard at ${vp.name}`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto("/");
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(1_000);

      await expect(page).toHaveScreenshot(`responsive-dashboard-${vp.name}.png`, {
        fullPage: true,
        maxDiffPixels: 600,
        threshold: 0.03,
      });
    });
  }
});

// ══════════════════════════════════════════════════════════════════════════════
// Empty states — 空状态截图
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Visual Regression — Empty States", () => {
  test("404 page appearance", async ({ page }) => {
    await page.goto("/nonexistent-page-12345");
    await page.waitForLoadState("networkidle");

    const notFound = page.getByTestId("not-found-heading");
    if (await notFound.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await expect(page).toHaveScreenshot("state-404.png", {
        fullPage: true,
        maxDiffPixels: 300,
        threshold: 0.02,
      });
    }
  });

  test("login page appearance", async ({ page }) => {
    await page.goto("/login");
    await page.waitForLoadState("networkidle");

    await expect(page).toHaveScreenshot("state-login.png", {
      fullPage: true,
      maxDiffPixels: 300,
      threshold: 0.02,
    });
  });
});
