import { defineConfig, devices } from "@playwright/test";

// E2E against the real FastAPI and the production build, with a scripted LLM
// (tests/web/e2e_server.py). No real model is ever called. Build first: npm run build.
const PORT = 8799;
const DEMO_PORT = 8798; // same app in demo mode (ADR-0008)

export default defineConfig({
  testDir: "tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    locale: "pt-BR",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", testIgnore: /demo\.spec/, use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", testIgnore: /demo\.spec/, use: { ...devices["Pixel 7"] } },
    {
      name: "demo-desktop",
      testMatch: /demo\.spec/,
      use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${DEMO_PORT}` },
    },
    {
      name: "demo-mobile",
      testMatch: /demo\.spec/,
      use: { ...devices["Pixel 7"], baseURL: `http://127.0.0.1:${DEMO_PORT}` },
    },
  ],
  webServer: [
    {
      command: `uv run python ../tests/web/e2e_server.py ${PORT}`,
      url: `http://127.0.0.1:${PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `uv run python ../tests/web/e2e_server.py ${DEMO_PORT} demo`,
      url: `http://127.0.0.1:${DEMO_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
