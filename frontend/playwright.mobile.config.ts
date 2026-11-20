import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./mobile/tests",
  outputDir: "./test-results/mobile",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:8771",
    channel: process.env.PLAYWRIGHT_CHANNEL || "chrome",
    headless: true,
    hasTouch: true,
    viewport: { width: 844, height: 390 },
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      "pnpm exec vite preview --config vite.mobile.config.ts --outDir ../dist-mobile --host 127.0.0.1 --port 8771 --strictPort",
    url: "http://127.0.0.1:8771",
    reuseExistingServer: false,
  },
});
