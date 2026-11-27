import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60000,
  use: {
    baseURL: "http://localhost:3000",
    trace: "off",
    channel: "chrome", // 复用系统 Chrome，无需下载 Playwright Chromium
  },
  // 需要手动先启动后端(:8000)与前端(:3000)
});
