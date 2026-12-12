import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";

import { expect, type Page } from "@playwright/test";

export const PASSWORD = "mat-khau-thu-123";

export function newEmail(tag: string): string {
  return `${tag}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@vidu.test`;
}

export async function register(page: Page, email: string, shop = "Shop Áo Thun") {
  await page.goto("/dang-ky");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Mật khẩu").fill(PASSWORD);
  await page.getByLabel("Tên shop").fill(shop);
  await page.getByRole("button", { name: "Tạo tài khoản" }).click();
  await expect(page).toHaveURL(/\/w\/[0-9a-f-]{36}$/);
}

export function workspaceId(page: Page): string {
  const m = page.url().match(/\/w\/([0-9a-f-]{36})/);
  if (!m) throw new Error(`không thấy workspace trong ${page.url()}`);
  return m[1];
}

/** Mua gói như thật: tạo đơn rồi gọi webhook Sepay giả. Gói Khởi đầu kèm 240 credit. */
export async function buyPlan(page: Page, planId = "tron_goi_khoi_dau") {
  const res = await page.request.post(`/api/app/w/${workspaceId(page)}/plan-orders`, { data: { plan_id: planId } });
  expect(res.status()).toBe(201);
  const order = await res.json();
  await sepayWebhook(page, order.code, order.amount_vnd);
  await page.reload();
}

/** Link trong thư mới nhất gửi tới `email` (API thử ghi thư ra file thay vì gửi). */
export async function mailLink(email: string, pathname: string): Promise<string> {
  const dir = STACK ? path.join(process.env.XVAI_E2E_COMPOSE_DIR ?? path.join(__dirname, "../.."), "storage/thu_thu")
    : path.join(os.tmpdir(), "xvai-e2e-mail-8090");
  let found = "";
  await expect(() => {
    const mails = fs.readdirSync(dir).map((f) => path.join(dir, f))
      .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)
      .map((f) => fs.readFileSync(f, "utf-8")).filter((m) => m.startsWith(`${email}\n`));
    found = mails.map((m) => m.match(new RegExp(`${pathname}#ma=[\\w-]+`))?.[0]).find(Boolean) ?? "";
    expect(found).not.toBe("");
  }).toPass({ timeout: 10_000 });
  return found;
}

export async function sepayWebhook(page: Page, code: string, amount: number) {
  const res = await page.request.post("/api/app/webhooks/sepay", {
    headers: { Authorization: "Apikey e2e-sepay-key" },
    data: { id: Date.now() + Math.floor(Math.random() * 1e6), transferType: "in", transferAmount: amount,
      content: `CHUYEN TIEN ${code}`, gateway: "TEST", accountNumber: "0000000000" },
  });
  expect(res.ok()).toBeTruthy();
}

export const CLIP = path.join(__dirname, "../../test/resources/xvai/clip-1.mp4");

export async function fillSalesForm(page: Page) {
  await page.getByLabel("Clip hoặc ảnh sản phẩm").setInputFiles(CLIP);
  await page.getByLabel("Tên sản phẩm").fill("Áo thun cotton");
  await page.getByLabel("Điểm nổi bật của sản phẩm (mỗi dòng một ý)").fill("Vải mát\nForm rộng");
  await page.getByLabel("Số phiên bản hook muốn tạo").fill("1");
  await page.getByLabel("Độ dài video mong muốn (giây)").fill("15");
}

/** Chế độ nghiệm thu: chạy vào stack docker compose thật (đường ống thật, chậm hơn). */
export const STACK = Boolean(process.env.XVAI_E2E_BASE_URL);
export const JOB_TIMEOUT = STACK ? 600_000 : 30_000;

/** Cấp quyền quản trị bằng lệnh máy chủ (như ngoài đời: không có API tự nâng quyền). */
export function promoteAdmin(email: string) {
  if (STACK) {
    execFileSync("docker", ["compose", "exec", "-T", "api", "python3", "-m", "app.xvai.saas.admin", "promote", email],
      { cwd: process.env.XVAI_E2E_COMPOSE_DIR ?? path.join(__dirname, "../..") });
    return;
  }
  const base = process.env.XVAI_TEST_DATABASE_URL;
  if (!base) throw new Error("thiếu XVAI_TEST_DATABASE_URL");
  const url = new URL(base.replace("postgresql+psycopg://", "postgresql://"));
  url.pathname = `${url.pathname}_e2e`;
  execFileSync("uv", ["run", "--no-sync", "python", "-m", "app.xvai.saas.admin", "promote", email], {
    cwd: path.join(__dirname, "../.."),
    env: { ...process.env, XVAI_DATABASE_URL: url.toString().replace("postgresql://", "postgresql+psycopg://") },
  });
}

/** Tắt duyệt kịch bản (T6.1) để job chạy thẳng tới khi xong, như trước khi có màn duyệt. */
export async function skipReview(page: Page) {
  await page.getByLabel("Duyệt kịch bản trước khi dựng").uncheck();
}

/** Bấm một mục menu. Điện thoại: mục không nằm ở thanh dưới thì mở "Thêm" trước (T6.13). */
export async function nav(page: Page, label: string) {
  const link = page.getByRole("link", { name: label, exact: true });
  if ((await link.count()) === 0) await page.getByRole("button", { name: "Thêm mục" }).click();
  await link.click();
}
