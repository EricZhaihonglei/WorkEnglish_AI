import { test, expect } from "@playwright/test";

// 浏览器 E2E 冒烟：需要后端运行（http://localhost:8000）与前端 dev/build 服务（http://localhost:3000）。
// 使用系统 Chrome（playwright.config.ts 中 channel: "chrome"），无需下载 Playwright Chromium。

test("登录页可以访问并包含关键元素", async ({ page }) => {
  await page.goto("http://localhost:3000/login");
  await expect(page.getByText("登录 WorkEnglish AI")).toBeVisible();
  await expect(page.locator("#email")).toBeVisible();
  await expect(page.locator("#password")).toBeVisible();
});

test("注册→onboarding→dashboard 冒烟（依赖后端可用）", async ({ page }) => {
  const email = `e2e-${Date.now()}@test.dev`;
  await page.goto("http://localhost:3000/register");
  // 等待 React hydration 完成（dev 模式编译较慢，避免点击触发原生表单刷新）
  await page.waitForLoadState("networkidle");
  await page.fill("#email", email);
  await page.fill("#password", "Passw0rd!123");
  await page.getByRole("button", { name: "注册并开始" }).click();
  await page.waitForURL("**/onboarding", { timeout: 20000 });
  await page.waitForLoadState("networkidle");
  // 三个下拉框：岗位 / 英语等级 / 学习目标（onboarding 页顺序）
  const selects = page.locator("select");
  await selects.nth(0).selectOption({ label: "AI 应用开发工程师" });
  await selects.nth(1).selectOption("intermediate");
  await selects.nth(2).selectOption("project_presentation");
  await page.getByRole("button", { name: "保存并进入学习首页" }).click();
  await page.waitForURL("**/dashboard", { timeout: 20000 });
  await expect(page.getByText("我的项目")).toBeVisible();
});

test("Release 2 三个新页面可访问且无占位角标", async ({ page }) => {
  const email = `e2e-r2-${Date.now()}@test.dev`;
  await page.goto("http://localhost:3000/register");
  await page.waitForLoadState("networkidle");
  await page.fill("#email", email);
  await page.fill("#password", "Passw0rd!123");
  await page.getByRole("button", { name: "注册并开始" }).click();
  await page.waitForURL((u) => /\/onboarding$|\/dashboard$/.test(u.pathname), { timeout: 20000 });
  if (page.url().includes("/onboarding")) {
    await page.waitForLoadState("networkidle");
    const selects = page.locator("select");
    await selects.nth(0).selectOption({ label: "AI 应用开发工程师" });
    await selects.nth(1).selectOption("intermediate");
    await selects.nth(2).selectOption("project_presentation");
    await page.getByRole("button", { name: "保存并进入学习首页" }).click();
    await page.waitForURL("**/dashboard", { timeout: 20000 });
  }

  for (const [path, title] of [
    ["/conversations", "AI 场景练习"],
    ["/vocabulary", "我的词库"],
    ["/reports", "学习报告"],
  ]) {
    await page.goto(`http://localhost:3000${path}`);
    await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible({ timeout: 10000 });
  }
  await expect(page.locator('nav a:has-text("规划中")')).toHaveCount(0);
});
