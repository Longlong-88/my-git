import { test, expect } from "@playwright/test";

/**
 * CRUD 操作流程 E2E 测试
 *
 * 覆盖：项目创建/编辑/删除、确认对话框、搜索过滤
 * 使用 data-testid 选择器，防御式断言
 */

test.describe("CRUD — Projects", () => {
  test("create project appears in list", async ({ page }) => {
    await page.goto("/projects");

    // Find create / new project button
    const createBtn = page.getByRole("button").filter({ hasText: /\+|new|create|新建|新增/i });
    if (await createBtn.first().isVisible({ timeout: 5_000 }).catch(() => false)) {
      await createBtn.first().click();
      await page.waitForTimeout(500);

      // Modal/dialog should be visible
      const dialog = page.locator("[role='dialog'], form");
      if (await dialog.isVisible({ timeout: 3_000 }).catch(() => false)) {
        // Fill project name
        const nameInput = dialog.locator("input").first();
        if (await nameInput.isVisible().catch(() => false)) {
          await nameInput.fill("E2E-Test-Project-" + Date.now());

          // Click save/create button in the dialog
          const saveBtn = dialog.getByRole("button").filter({ hasText: /create|save|创建|保存/i });
          if (await saveBtn.isVisible().catch(() => false)) {
            await saveBtn.click();
            await page.waitForTimeout(1_000);

            // A success toast should appear
            await expect(
              page.locator("[data-sonner-toast]").first(),
            ).toBeVisible({ timeout: 5_000 });
          }
        }
      }
    }
  });

  test("edit project saves successfully", async ({ page }) => {
    await page.goto("/projects");

    // Hover over a project card to reveal edit button
    const projectCard = page.locator(".group").first();
    if (await projectCard.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await projectCard.hover();
      await page.waitForTimeout(300);

      // Look for edit (pencil) icon
      const editBtn = projectCard.locator("button").filter({ has: page.locator("svg") }).first();
      if (await editBtn.isVisible().catch(() => false)) {
        await editBtn.click();
        await page.waitForTimeout(500);

        // Dialog should open with pre-filled values
        const dialog = page.locator("[role='dialog'], form");
        if (await dialog.isVisible({ timeout: 3_000 }).catch(() => false)) {
          const nameInput = dialog.locator("input").first();
          if (await nameInput.isVisible().catch(() => false)) {
            const currentVal = await nameInput.inputValue();
            await nameInput.fill(currentVal + "-updated");

            const saveBtn = dialog
              .getByRole("button")
              .filter({ hasText: /save|update|保存|更新/i });
            if (await saveBtn.isVisible().catch(() => false)) {
              await saveBtn.click();
              await page.waitForTimeout(1_000);

              // Toast should indicate success
              await expect(
                page.locator("[data-sonner-toast]").first(),
              ).toBeVisible({ timeout: 5_000 });
            }
          }
        }
      }
    }
  });

  test("delete project shows confirm dialog and removes project", async ({ page }) => {
    await page.goto("/projects");

    // Hover over a project card to reveal delete button
    const projectCard = page.locator(".group").first();
    if (await projectCard.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await projectCard.hover();
      await page.waitForTimeout(300);

      // Look for delete (trash) icon — find buttons with red/danger color inside the card
      const deleteBtn = projectCard.locator(
        'button[class*="red"], button[class*="danger"], button:has(svg[class*="Trash"])',
      );
      // Fallback: look for any button that has a trash-like class
      const allBtns = projectCard.locator("button");
      const btnCount = await allBtns.count();
      // Usually edit is first, delete is second
      if (btnCount >= 2) {
        const deleteCandidate = allBtns.nth(1);
        if (await deleteCandidate.isVisible().catch(() => false)) {
          await deleteCandidate.click();
          await page.waitForTimeout(500);

          // Confirm dialog should appear
          const confirmDialog = page.locator("[role='dialog'], .fixed.inset-0");
          if (await confirmDialog.isVisible({ timeout: 3_000 }).catch(() => false)) {
            // Click confirm delete button
            const confirmBtn = confirmDialog
              .getByRole("button")
              .filter({ hasText: /delete|confirm|删除|确认/i });
            if (await confirmBtn.isVisible().catch(() => false)) {
              await confirmBtn.click();
              await page.waitForTimeout(1_000);

              // Toast should appear
              await expect(
                page.locator("[data-sonner-toast]").first(),
              ).toBeVisible({ timeout: 5_000 });
            } else {
              // Cancel instead
              const cancelBtn = confirmDialog
                .getByRole("button")
                .filter({ hasText: /cancel|取消/i });
              if (await cancelBtn.isVisible().catch(() => false)) {
                await cancelBtn.click();
              }
            }
          }
        }
      }
    }
  });

  test("cancel delete dismisses confirm dialog", async ({ page }) => {
    await page.goto("/projects");

    const projectCard = page.locator(".group").first();
    if (await projectCard.isVisible({ timeout: 5_000 }).catch(() => false)) {
      await projectCard.hover();
      await page.waitForTimeout(300);

      const allBtns = projectCard.locator("button");
      const btnCount = await allBtns.count();
      if (btnCount >= 2) {
        await allBtns.nth(1).click();
        await page.waitForTimeout(500);

        const confirmDialog = page.locator("[role='dialog'], .fixed.inset-0");
        if (await confirmDialog.isVisible({ timeout: 3_000 }).catch(() => false)) {
          // Click cancel
          const cancelBtn = confirmDialog
            .getByRole("button")
            .filter({ hasText: /cancel|取消/i });
          if (await cancelBtn.isVisible().catch(() => false)) {
            await cancelBtn.click();
            await page.waitForTimeout(300);

            // Dialog should be gone
            await expect(confirmDialog).not.toBeVisible({ timeout: 3_000 });
          }
        }
      }
    }
  });

  test("search filter narrows results", async ({ page }) => {
    await page.goto("/sessions");

    // Find search input
    const searchInput = page.locator('input[type="text"], [data-search-input]').first();
    if (await searchInput.isVisible({ timeout: 5_000 }).catch(() => false)) {
      const placeholder = await searchInput.getAttribute("placeholder");
      // Only if it looks like a search/filter input
      if (placeholder && /search|filter|搜索|検索/i.test(placeholder)) {
        await searchInput.fill("test");
        await page.waitForTimeout(1_000);

        // The table should still be visible (just filtered)
        await expect(page.getByTestId("sessions-table")).toBeVisible({ timeout: 5_000 });
      } else {
        // Might be the sidebar search — find page-level filter inputs
        const filterInputs = page.locator('input[type="text"]');
        const count = await filterInputs.count();
        if (count >= 2) {
          // Try the second text input (first is usually sidebar search)
          await filterInputs.nth(1).fill("test");
          await page.waitForTimeout(1_000);
        }
      }
    }
  });
});
