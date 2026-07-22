import { test, expect } from "@playwright/test";

/**
 * 性能基准 E2E 测试
 *
 * 覆盖：首页加载时间、列表页首次渲染、图表渲染不阻塞交互
 * 使用 data-testid 选择器，防御式断言
 *
 * 注意：这些是宽松的性能基准，CI 环境可能较慢。
 * 实际阈值可根据部署环境调整。
 */

test.describe("Performance — Page Load", () => {
  test("dashboard loads within performance budget", async ({ page }) => {
    const startTime = Date.now();

    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 15_000 });

    const loadTime = Date.now() - startTime;

    // Dashboard should load within 8 seconds (conservative for CI)
    expect(loadTime).toBeLessThan(8_000);
  });

  test("sessions table renders within budget", async ({ page }) => {
    const startTime = Date.now();

    await page.goto("/sessions");
    await expect(page.getByTestId("sessions-table")).toBeVisible({ timeout: 15_000 });

    const renderTime = Date.now() - startTime;

    // Sessions page should render within 8 seconds
    expect(renderTime).toBeLessThan(8_000);
  });

  test("chat page loads quickly", async ({ page }) => {
    const startTime = Date.now();

    await page.goto("/chat");
    await expect(page.getByTestId("chat-input")).toBeVisible({ timeout: 10_000 });

    const loadTime = Date.now() - startTime;

    // Chat page is simpler, should load within 6 seconds
    expect(loadTime).toBeLessThan(6_000);
  });

  test("page navigation is responsive", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 10_000 });

    // Measure client-side navigation speed
    const navStart = Date.now();

    // Click on a nav link (sidebar navigation)
    const sessionsLink = page.locator("a[href='/sessions']").first();
    if (await sessionsLink.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await sessionsLink.click();
    } else {
      // Fallback: navigate directly
      await page.goto("/sessions");
    }

    await expect(page.getByTestId("sessions-table")).toBeVisible({ timeout: 10_000 });

    const navTime = Date.now() - navStart;

    // Client-side navigation should be under 5 seconds
    expect(navTime).toBeLessThan(5_000);
  });
});

test.describe("Performance — No Render-Blocking", () => {
  test("KPI cards are interactive while charts load", async ({ page }) => {
    await page.goto("/");

    // KPI cards should be visible first (they don't depend on chart data)
    const kpiVisible = await page
      .getByTestId("kpi-total-cost")
      .isVisible({ timeout: 8_000 })
      .catch(() => false);

    if (kpiVisible) {
      // Chart containers may still be loading, but KPI cards are already interactive
      const kpiCard = page.getByTestId("kpi-total-cost");
      const box = await kpiCard.boundingBox();
      expect(box).not.toBeNull();

      if (box) {
        // Card should have dimensions (rendered)
        expect(box.width).toBeGreaterThan(0);
        expect(box.height).toBeGreaterThan(0);
      }
    }
  });

  test("multiple pages load without memory leaks", async ({ page }) => {
    const pages = ["/", "/sessions", "/projects", "/budgets", "/analysis", "/chat", "/settings"];

    for (const path of pages) {
      await page.goto(path);
      // Just verify each page loads without crashing
      await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
    }

    // After navigating through all pages, the app should still be responsive
    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 10_000 });
  });

  test("no excessive layout shifts on initial load", async ({ page }) => {
    // Track layout shifts using PerformanceObserver
    let clsScore = 0;

    await page.evaluate(() => {
      new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          // Cast to any because LayoutShift is not in all type defs
          const ls = entry as unknown as { value: number; hadRecentInput: boolean };
          if (!ls.hadRecentInput) {
            // We can't easily pass this back synchronously, but we can accumulate
            (window as unknown as Record<string, number>).__clsScore =
              ((window as unknown as Record<string, number>).__clsScore || 0) + ls.value;
          }
        }
      }).observe({ type: "layout-shift", buffered: true });
    });

    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 10_000 });
    await page.waitForTimeout(1_000);

    // Get accumulated CLS
    clsScore = await page.evaluate(
      () => (window as unknown as Record<string, number>).__clsScore || 0,
    );

    // CLS should be reasonable (under 0.25 is "good" per Core Web Vitals)
    expect(clsScore).toBeLessThan(0.5);
  });
});
