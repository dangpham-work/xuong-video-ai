import { defineConfig, devices } from "@playwright/test";

// Test giao diện chạy với API thật (scripts/xvai/e2e_api.py) và Postgres trong XVAI_TEST_DATABASE_URL.
// Nghiệm thu (T2.13): đặt XVAI_E2E_BASE_URL (vd. http://127.0.0.1:3000 của docker compose) thì chạy
// thẳng vào stack đó, đường ống thật, không tự bật server.
const API_PORT = 8090;
const WEB_PORT = 3100;
const STACK = process.env.XVAI_E2E_BASE_URL;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: STACK ?? `http://127.0.0.1:${WEB_PORT}`,
    ...devices["Pixel 7"], // điện thoại trước (412 px)
    locale: "vi-VN",
    trace: "retain-on-failure",
  },
  webServer: STACK ? [] : [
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
