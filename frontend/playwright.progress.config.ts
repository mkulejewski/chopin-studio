import { defineConfig } from "@playwright/test";
import { isolatedApp } from "./playwright.shared";

const webServer = isolatedApp(8771, "progress");
if (!process.env.CHOPIN_TEST_FRONTEND_DIST) {
  throw new Error(
    "Set CHOPIN_TEST_FRONTEND_DIST to the isolated Linux frontend build",
  );
}
webServer.command =
  "bash -e -c '../.venv/bin/python ../tests/seed_progress_browser.py; exec ../.venv/bin/python -m chopin'";

export default defineConfig({
  outputDir: "./test-results/progress",
  testDir: "./e2e",
  testMatch: "progress.spec.ts",
  workers: 1,
  use: {
    headless: true,
    baseURL: "http://127.0.0.1:8771",
    channel: process.env.PLAYWRIGHT_CHANNEL,
    hasTouch: true,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "full-hd",
      use: { viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 },
    },
    {
      name: "compact-touch",
      use: { viewport: { width: 820, height: 1180 }, deviceScaleFactor: 1 },
    },
  ],
  webServer,
});
