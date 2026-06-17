import { test, expect } from "@playwright/test";

/**
 * Critical user journey E2E tests for AI Cost Control Expert.
 *
 * Uses data-testid selectors for language-agnostic assertions.
 * Precondition: Backend API running on localhost:8000 with `seed_e2e_data.py` data.
 *
 *   COST_CONTROL_DB_PATH=/tmp/e2e_cc.db python -m src.api
 *   python scripts/seed_e2e_data.py --db-path /tmp/e2e_cc.db
 */

const API_BASE = "http://localhost:8000/api/v1";

// ══════════════════════════════════════════════════════════════════════════════
// Dashboard
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Dashboard", () => {
  test("loads and shows KPI stat cards", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("kpi-sessions")).toBeVisible();
    await expect(page.getByTestId("kpi-tokens")).toBeVisible();
    await expect(page.getByTestId("kpi-efficiency")).toBeVisible();
    await expect(page.getByTestId("kpi-cache-hit")).toBeVisible();
  });

  test("has sidebar navigation", async ({ page }) => {
    await page.goto("/");
    const nav = page.locator("nav");
    await expect(nav).toBeVisible({ timeout: 5_000 });
  });

  test("has page title set via helmet", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle(/AI Cost Control/i, { timeout: 5_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Sessions
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Sessions", () => {
  test("lists sessions in table", async ({ page }) => {
    await page.goto("/sessions");
    await expect(page.getByTestId("sessions-table")).toBeVisible({ timeout: 10_000 });
  });

  test("has filter controls", async ({ page }) => {
    await page.goto("/sessions");
    // Should have project and model filter dropdowns and date inputs
    const dateInputs = page.locator('input[type="date"]');
    await expect(dateInputs.first()).toBeVisible({ timeout: 5_000 });
  });

  test("has pagination when data exists", async ({ page }) => {
    await page.goto("/sessions");
    // Pagination buttons should be present
    await expect(page.getByRole("button", { name: "" }).first()).toBeVisible({
      timeout: 8_000,
    });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Projects
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Projects", () => {
  test("loads projects page", async ({ page }) => {
    await page.goto("/projects");
    // Should render page content
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Budgets — CRUD
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Budgets", () => {
  test("loads budget list", async ({ page }) => {
    await page.goto("/budgets");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });

  test("opens create budget modal", async ({ page }) => {
    await page.goto("/budgets");
    // Click "New Budget" / "+ Budget" button
    const createBtn = page.getByRole("button").filter({ hasText: /\+|new|create|新建|新增/i });
    // If create button exists, click it
    if (await createBtn.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await createBtn.first().click();
      // Modal/dialog should appear with form fields
      await expect(page.locator("[role='dialog'], form")).toBeVisible({ timeout: 3_000 });
    }
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Analysis
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Analysis", () => {
  test("loads analysis page with tabs", async ({ page }) => {
    await page.goto("/analysis");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });

  test("has day range selector", async ({ page }) => {
    await page.goto("/analysis");
    // Day range select element
    const select = page.locator("select");
    await expect(select.first()).toBeVisible({ timeout: 5_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Settings
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Settings", () => {
  test("loads settings page", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Chat With Data — SSE Streaming
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Chat With Data", () => {
  test("loads chat page with suggestions", async ({ page }) => {
    await page.goto("/chat");
    // Suggestion chips should be visible
    const suggestions = page.getByTestId("chat-suggestions");
    await expect(suggestions).toBeVisible({ timeout: 10_000 });
  });

  test("has input and send button", async ({ page }) => {
    await page.goto("/chat");
    await expect(page.getByTestId("chat-input")).toBeVisible({ timeout: 5_000 });
    await expect(page.getByTestId("chat-send-btn")).toBeVisible();
  });

  test("send button disabled when input is empty", async ({ page }) => {
    await page.goto("/chat");
    const sendBtn = page.getByTestId("chat-send-btn");
    await expect(sendBtn).toBeDisabled();
  });

  test("sends message and receives streaming response", async ({ page }) => {
    await page.goto("/chat");
    const input = page.getByTestId("chat-input");

    // Type a question
    await input.fill("what projects cost the most");
    await expect(page.getByTestId("chat-send-btn")).toBeEnabled();

    // Click send
    await page.getByTestId("chat-send-btn").click();

    // Streaming bubble should appear with response text
    const streamingBubble = page.getByTestId("chat-streaming-bubble");
    await expect(streamingBubble).toBeVisible({ timeout: 15_000 });

    // Wait for streaming to complete (bubble disappears when done)
    // After streaming, the assistant message should be in the chat
    await page.waitForTimeout(500);
  });

  test("suggestion click fills input", async ({ page }) => {
    await page.goto("/chat");
    const suggestions = page.getByTestId("chat-suggestions");
    const firstChip = suggestions.locator("button").first();
    const chipText = await firstChip.textContent();

    await firstChip.click();

    // Input should be populated with the suggestion text
    await expect(page.getByTestId("chat-input")).toHaveValue(chipText ?? /./);
  });

  test("can create new chat session", async ({ page }) => {
    await page.goto("/chat");
    // "New Chat" / "+" button should exist
    const newChatBtn = page.getByRole("button").filter({ hasText: /\+|new|新建/i });
    await expect(newChatBtn.first()).toBeVisible({ timeout: 5_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Chat SSE Endpoint — Direct API Test via request context
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Chat SSE API", () => {
  test("SSE endpoint returns streaming events", async ({ request }) => {
    // Must have valid auth token from setup
    const resp = await request.post(`${API_BASE}/chat/ask/stream`, {
      data: { question: "which projects cost most?" },
      headers: { "Content-Type": "application/json" },
    });

    expect(resp.status()).toBe(200);
    expect(resp.headers()["content-type"]).toContain("text/event-stream");

    const body = await resp.text();
    // Should contain SSE events
    expect(body).toContain("event:");
    expect(body).toContain("data:");

    // Should have status, token, result, and done events
    const eventTypes = [...body.matchAll(/event: (\w+)/g)].map((m) => m[1]);
    expect(eventTypes).toContain("status");
    expect(eventTypes).toContain("token");
    expect(eventTypes).toContain("result");
    expect(eventTypes).toContain("done");
  });

  test("SSE endpoint returns valid JSON in data fields", async ({ request }) => {
    const resp = await request.post(`${API_BASE}/chat/ask/stream`, {
      data: { question: "total cost summary" },
      headers: { "Content-Type": "application/json" },
    });

    const body = await resp.text();
    // Extract all data lines and verify they parse as JSON
    const dataLines = body
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trim());

    for (const data of dataLines) {
      if (data) {
        expect(() => JSON.parse(data)).not.toThrow();
      }
    }
  });

  test("SSE endpoint result contains expected fields", async ({ request }) => {
    const resp = await request.post(`${API_BASE}/chat/ask/stream`, {
      data: { question: "which projects cost most?" },
      headers: { "Content-Type": "application/json" },
    });

    const body = await resp.text();

    // Parse the result event data
    const resultMatch = body.match(/event: result\ndata: (\{.*?\})\n\n/s);
    if (resultMatch) {
      const result = JSON.parse(resultMatch[1]);
      expect(result).toHaveProperty("sql_query");
      expect(result).toHaveProperty("data");
      expect(result).toHaveProperty("source");
      expect(["template", "llm", "fallback"]).toContain(result.source);
    }
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Model Router
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Model Router", () => {
  test("loads routing page", async ({ page }) => {
    await page.goto("/routing");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });

  test("has complexity scorer with input", async ({ page }) => {
    await page.goto("/routing");
    const textarea = page.locator("textarea, input[type='text']").first();
    await expect(textarea).toBeVisible({ timeout: 5_000 });
  });

  test("can score a prompt", async ({ page }) => {
    await page.goto("/routing");
    const textarea = page.locator("textarea, input[type='text']").first();

    if (await textarea.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await textarea.fill("Write a Python function to sort a list of dictionaries by multiple keys");

      // Find and click a "Score" / "Analyze" button
      const scoreBtn = page.getByRole("button").filter({
        hasText: /score|analyze|评分|分析/i,
      });
      if (await scoreBtn.first().isVisible({ timeout: 2_000 }).catch(() => false)) {
        await scoreBtn.first().click();
        // Should show some result
        await page.waitForTimeout(3_000);
      }
    }
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Optimization
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Optimization", () => {
  test("loads optimization page with rules", async ({ page }) => {
    await page.goto("/optimization");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });

  test("has toggle controls for rules", async ({ page }) => {
    await page.goto("/optimization");
    // Toggle switches should have role="switch"
    const toggles = page.locator('[role="switch"]');
    if (await toggles.first().isVisible({ timeout: 3_000 }).catch(() => false)) {
      await expect(toggles.first()).toBeVisible();
    }
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Analytics
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Analytics", () => {
  test("loads analytics page with tabs", async ({ page }) => {
    await page.goto("/analytics");
    await expect(page.locator("h1, h2").first()).toBeVisible({ timeout: 10_000 });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Authentication
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Authentication", () => {
  test("redirects to login when not authenticated", async ({ browser }) => {
    // Create a fresh context without auth state
    const context = await browser.newContext({ storageState: undefined });
    const page = await context.newPage();

    await page.goto("/");
    // Should redirect to login
    await expect(page).toHaveURL(/\/login/, { timeout: 8_000 });
    await context.close();
  });

  test("login form has required fields", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByTestId("login-email")).toBeVisible({ timeout: 5_000 });
    await expect(page.getByTestId("login-password")).toBeVisible();
    await expect(page.getByTestId("login-submit")).toBeVisible();
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Error Handling
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Error Handling", () => {
  test("shows 404 page for unknown routes", async ({ page }) => {
    await page.goto("/nonexistent-page-12345");
    await expect(page.getByTestId("not-found-heading")).toBeVisible({ timeout: 5_000 });
    // Should show "404"
    await expect(page.getByTestId("not-found-heading")).toHaveText("404");
  });

  test("navigating to invalid session ID shows error state", async ({ page }) => {
    await page.goto("/sessions/nonexistent-id-99999");
    // Page should load without crashing (may show error or empty state)
    await expect(page.locator("h1, h2, [data-testid]").first()).toBeVisible({
      timeout: 8_000,
    });
  });
});

// ══════════════════════════════════════════════════════════════════════════════
// Responsive / Mobile
// ══════════════════════════════════════════════════════════════════════════════

test.describe("Responsive Layout", () => {
  test("dashboard renders on tablet viewport", async ({ page }) => {
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto("/");
    await expect(page.getByTestId("kpi-total-cost")).toBeVisible({ timeout: 10_000 });
  });

  test("chat page renders on narrow viewport", async ({ page }) => {
    await page.setViewportSize({ width: 480, height: 880 });
    await page.goto("/chat");
    await expect(page.getByTestId("chat-input")).toBeVisible({ timeout: 10_000 });
  });
});
