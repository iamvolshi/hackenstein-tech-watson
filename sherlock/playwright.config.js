import { defineConfig } from "@playwright/test";

const externalBaseURL = process.env.SHERLOCK_E2E_BASE_URL || "";
const localBaseURL = "http://127.0.0.1:4173";

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 420_000,
  expect: { timeout: 30_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: [["line"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  webServer: externalBaseURL ? undefined : {
    command: "node tools/serve-public.mjs --port 4173",
    url: `${localBaseURL}/app`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    stdout: "pipe",
    stderr: "pipe",
  },
  use: {
    baseURL: externalBaseURL || localBaseURL,
    headless: process.env.SHERLOCK_E2E_HEADED !== "1",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "retain-on-failure"
  }
});
