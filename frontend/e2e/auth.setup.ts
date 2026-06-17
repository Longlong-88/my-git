import { test as setup, expect } from "@playwright/test";
import { fileURLToPath } from "url";
import path from "path";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const AUTH_FILE = path.join(__dirname, ".auth/user.json");

/**
 * Auth setup: registers a test user and saves the authentication state.
 * Runs before all other E2E tests (see playwright.config.ts dependencies).
 */
setup("register and authenticate", async ({ request }) => {
  const API_BASE = "http://localhost:8000/api/v1";

  // Try to register (may fail if user already exists — that's fine)
  const registerResp = await request.post(`${API_BASE}/auth/register`, {
    data: {
      email: "e2e@test.com",
      username: "e2etest",
      password: "TestPass123!",
      password_confirm: "TestPass123!",
    },
  });

  // 201 = created, 409 = already exists (from previous run)
  expect([201, 409]).toContain(registerResp.status());

  // Login to get tokens
  const loginResp = await request.post(`${API_BASE}/auth/login`, {
    data: { email: "e2e@test.com", password: "TestPass123!" },
  });

  expect(loginResp.status()).toBe(200);
  const tokens = await loginResp.json();

  // Save auth state for subsequent tests
  await setup.context().storageState({
    path: AUTH_FILE,
  });

  // Also store tokens in localStorage via page
  const page = await setup.context().newPage();
  await page.goto("/login");

  await page.evaluate(
    ({ access, refresh }) => {
      localStorage.setItem("access_token", access);
      localStorage.setItem("refresh_token", refresh);
    },
    {
      access: tokens.access_token,
      refresh: tokens.refresh_token,
    },
  );

  await page.close();
});
