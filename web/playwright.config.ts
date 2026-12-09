import { defineConfig, devices } from "@playwright/test";

// Test giao diện chạy với API thật (scripts/xvai/e2e_api.py) và Postgres trong XVAI_TEST_DATABASE_URL.
const API_PORT = 8090;
const WEB_PORT = 3100;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    ...devices["Pixel 7"], // điện thoại trước (412 px)
    locale: "vi-VN",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `uv run --no-sync python scripts/xvai/e2e_api.py --port ${API_PORT} --web-origin http://127.0.0.1:${WEB_PORT} --fake-runner --step-seconds 1`,
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/api/app/topup-packages`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx next dev -p ${WEB_PORT} -H 127.0.0.1`,
      url: `http://127.0.0.1:${WEB_PORT}/icon.svg`,
      env: { XVAI_API_URL: `http://127.0.0.1:${API_PORT}` },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
