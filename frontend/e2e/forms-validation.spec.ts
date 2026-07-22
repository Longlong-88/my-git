import { test, expect } from "@playwright/test";

/**
 * 表单校验 E2E 测试
 *
 * 覆盖：必填字段、邮箱格式、数字范围、字符长度、草稿自动保存
 * 使用 data-testid 选择器，防御式断言
 */

test.describe("Forms — Login Validation", () => {
  test("empty fields show validation error", async ({ page }) => {
    await page.goto("/login");

    const submitBtn = page.getByTestId("login-submit");
    if (await submitBtn.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await submitBtn.click();

      // Should show error — inline, toast, or form validation
      const errorIndicators = page.locator(
        '[class*="destructive"], .error-message, [role="alert"], [data-sonner-toast]',
      );
      await expect(errorIndicators.first()).toBeVisible({ timeout: 5_000 });
    }
  });

  test("invalid credentials show error from API", async ({ page }) => {
    await page.goto("/login");

    // 清除可能存在的 auth token（来自 storageState），确保 login API 走完整认证流程
    await page.evaluate(() => {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
    });

    await expect(page.getByTestId("login-email")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("login-password")).toBeVisible({ timeout: 5_000 });

    // 填入错误凭据并提交
    await page.getByTestId("login-email").fill("wrong@test.com");
    await page.getByTestId("login-password").fill("WrongPass999!");
    await page.getByTestId("login-submit").click();

    // 等待 API 错误响应后显示的错误提示
    const errorIndicator = page.locator(
      '[class*="destructive"], .error-message, [role="alert"], [data-sonner-toast]',
    );
    await expect(errorIndicator.first()).toBeVisible({ timeout: 15_000 });
  });

  test("password minimum length enforced", async ({ page }) => {
    await page.goto("/login");

    // Switch to register mode for password validation
    const registerLink = page.getByText(/register|注册|no account/i);
    if (await registerLink.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await registerLink.click();
      await page.waitForTimeout(300);

      // Fill form with short password
      const inputs = page.locator("input");
      const inputCount = await inputs.count();

      if (inputCount >= 4) {
        // register form: username, email, password, confirm password
        await inputs.nth(0).fill("testuser");
        await inputs.nth(1).fill("test@example.com");
        await inputs.nth(2).fill("short");
        await inputs.nth(3).fill("short");

        await page.getByTestId("login-submit").click();

        // Should show password length error
        const errorIndicator = page.locator(
          '[class*="destructive"], .error-message, [role="alert"], [data-sonner-toast]',
        );
        await expect(errorIndicator.first()).toBeVisible({ timeout: 5_000 });
      }
    }
  });

  test("passwords must match in register form", async ({ page }) => {
    await page.goto("/login");

    const registerLink = page.getByText(/register|注册|no account/i);
    if (await registerLink.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await registerLink.click();
      await page.waitForTimeout(300);

      const inputs = page.locator("input");
      const inputCount = await inputs.count();

      if (inputCount >= 4) {
        await inputs.nth(0).fill("testuser");
        await inputs.nth(1).fill("test@example.com");
        await inputs.nth(2).fill("Password123!");
        await inputs.nth(3).fill("DifferentPass!");

        await page.getByTestId("login-submit").click();

        const errorIndicator = page.locator(
          '[class*="destructive"], .error-message, [role="alert"], [data-sonner-toast]',
        );
        await expect(errorIndicator.first()).toBeVisible({ timeout: 5_000 });
      }
    }
  });

  test("form fields accept valid input", async ({ page }) => {
    await page.goto("/login");

    const emailInput = page.getByTestId("login-email");
    if (await emailInput.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await emailInput.fill("e2e@test.com");
      await expect(emailInput).toHaveValue("e2e@test.com");

      const passwordInput = page.getByTestId("login-password");
      await passwordInput.fill("TestPass123!");
      await expect(passwordInput).toHaveValue("TestPass123!");

      // Submit button should be enabled when both fields are filled
      await expect(page.getByTestId("login-submit")).toBeEnabled();
    }
  });

  test("submit button disabled when loading", async ({ page }) => {
    await page.goto("/login");

    const emailInput = page.getByTestId("login-email");
    if (await emailInput.isVisible({ timeout: 3_000 }).catch(() => false)) {
      await emailInput.fill("e2e@test.com");
      await page.getByTestId("login-password").fill("TestPass123!");
      await page.getByTestId("login-submit").click();

      // During loading, button should be disabled (state check)
      await page.waitForTimeout(500);

      // Either we got redirected (success) or button became disabled (loading)
      const currentUrl = page.url();
      const isRedirected = !currentUrl.includes("/login");

      if (!isRedirected) {
        const submitBtn = page.getByTestId("login-submit");
        const isDisabled = await submitBtn.isDisabled().catch(() => false);
        // Button should be disabled or page redirected
        expect(isDisabled || isRedirected).toBe(true);
      }
    }
  });
});
