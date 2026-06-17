import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright E2E test config for AI Cost Control Expert.
 *
 * Prerequisites:
 *   1. Backend API running on localhost:8000 (with test DB seeded)
 *      python scripts/seed_e2e_data.py --db-path /tmp/e2e_cc.db
 *      COST_CONTROL_DB_PATH=/tmp/e2e_cc.db python -m src.api
 *   2. Frontend dev server starts automatically via webServer
 *
 * Run:
 *   npm run test:e2e          # All tests (headless)
 *   npm run test:e2e -- --ui  # Interactive UI mode
 */

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: 1,
  reporter: [["html", { outputFolder: "playwright-report" }], ["list"]],

  timeout: 30_000,
  expect: { timeout: 10_000 },

  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },

  projects: [
    // Setup: register test user + get tokens
    {
      name: "setup",
      testMatch: /auth\.setup\.ts/,
    },

    // Authenticated tests
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        storageState: "e2e/.auth/user.json",
      },
      dependencies: ["setup"],
    },
  ],

  webServer: {
    command: "npm run dev -- --port 5173 --strictPort",
    url: "http://localhost:5173",
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
