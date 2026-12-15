import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";
import { isolatedApp } from "./playwright.shared";

const port = 8777;
const server = isolatedApp(port, "usage-study");
export default defineConfig({
  testDir: "./e2e-usage",
  outputDir: "./test-results/usage-study",
  workers: 1,
  use: {
    headless: true,
    baseURL: `http://127.0.0.1:${port}`,
    channel: process.env.PLAYWRIGHT_CHANNEL,
    viewport: { width: 1920, height: 1080 },
    hasTouch: true,
    trace: "retain-on-failure",
  },
  webServer: {
    ...server,
    env: {
      ...server.env,
      CHOPIN_TEST_FRONTEND_DIST: resolve(
        process.env.CHOPIN_TEST_FRONTEND_DIST ?? "dist",
      ),
    },
  },
});
