import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, promoteAdmin, register, sepayWebhook, workspaceId } from "./helpers";

async function openTopup(page: import("@playwright/test").Page) {
  await buyPlan(page); // nạp lẻ chỉ mở khi shop có gói
  await page.getByRole("link", { name: "Nạp thêm credit" }).click();
  await expect(page.getByRole("heading", { name: "Ví credit" })).toBeVisible();
  await page.getByRole("button", { name: /50\.000 đ/ }).click();
}

test("nap-tien-hien-qr-va-ma", async ({ page }) => {
  await register(page, newEmail("qr"));
  await openTopup(page);
  await expect(page.getByRole("img", { name: "Mã QR chuyển khoản" })).toBeVisible();
  const code = await page.getByTestId("ma-nap").textContent();
  expect(code).toMatch(/^XV[A-Z0-9]{6}$/);
  await expect(page.getByText("50.000 đ").first()).toBeVisible();
  await expect(page.getByText("0000000000")).toBeVisible();
  await expect(page.getByText("Đang chờ tiền về")).toBeVisible();
});

test("credit-tang-khi-webhook-ve", async ({ page }) => {
  await register(page, newEmail("wh"));
  await openTopup(page);
  const code = (await page.getByTestId("ma-nap").textContent())!;
  await sepayWebhook(page, code, 50000);
  await expect(page.getByText("Đã nhận 50 credit")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("so-du")).toHaveText("290");
  await expect(page.getByRole("list", { name: "Lịch sử credit" }).getByText("+50")).toBeVisible();
});

test("user-thuong-khong-vao-duoc-trang-quan-tri", async ({ page }) => {
  await register(page, newEmail("thuong"));
  await page.goto("/quan-tri");
  await expect(page.getByText("Bạn không có quyền vào trang quản trị")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Quản trị" })).toHaveCount(0);
});

test("quan-tri-tang-credit-va-khoa-tai-khoan", async ({ page, browser }) => {
  const shopEmail = newEmail("shop");
  const shop = await browser.newPage();
  await register(shop, shopEmail, "Shop Được Tặng");
  const adminEmail = newEmail("admin");
  await register(page, adminEmail);
  promoteAdmin(adminEmail);
  await page.goto("/quan-tri");
  await expect(page.getByRole("heading", { name: "Quản trị" })).toBeVisible();
  await page.getByLabel("Tìm tài khoản theo email").fill(shopEmail);
  await page.getByRole("button", { name: "Tìm" }).click();
  const row = page.getByRole("listitem").filter({ hasText: shopEmail });
  await row.getByLabel("Số credit").fill("30");
  await row.getByLabel("Lý do").fill("Tặng dùng thử");
  await row.getByRole("button", { name: "Tặng credit" }).click();
  await expect(row.getByText("Shop Được Tặng: 30 credit")).toBeVisible();
  await row.getByRole("button", { name: "Khóa tài khoản" }).click();
  await expect(row.getByRole("button", { name: "Mở khóa" })).toBeVisible();
  await shop.reload();
  await expect(shop.getByText("Tài khoản đang bị khóa, hãy liên hệ quản trị viên")).toBeVisible();
});

test("bieu-do-csv-va-phieu-thu", async ({ page }) => {
  await register(page, newEmail("phieuthu"), "Shop Phiếu Thu");
  await buyPlan(page);
  const wid = workspaceId(page);
  await page.goto(`/w/${wid}/vi`);
  await expect(page.getByRole("region", { name: "Credit đã dùng 14 ngày" })).toContainText("Tổng 0 credit");
  const csv = await page.request.get(`/api/app/w/${wid}/wallet/export.csv`);
  expect(csv.status()).toBe(200);
  expect(await csv.text()).toContain("Nạp credit");
  await page.getByRole("link", { name: "Xem phiếu thu" }).click();
  await expect(page.getByRole("heading", { name: "Phiếu thu" })).toBeVisible();
  await expect(page.getByRole("article").getByText("Shop Phiếu Thu")).toBeVisible();
  await expect(page.getByText("không phải hóa đơn giá trị gia tăng")).toBeVisible();
  await expect(page.getByRole("button", { name: "In hoặc lưu PDF" })).toBeVisible();
});

test("quan-tri-kinh-doanh-va-may-gpu", async ({ page }) => {
  const email = newEmail("quantri-kd");
  await register(page, email);
  promoteAdmin(email);
  await page.goto("/quan-tri");
  const biz = page.getByRole("region", { name: "Kinh doanh" });
  await expect(biz.getByText("Lãi gộp", { exact: true }).first()).toBeVisible();
  await biz.getByRole("button", { name: "30 ngày" }).click();
  await expect(biz.getByRole("button", { name: "30 ngày" })).toHaveAttribute("aria-pressed", "true");
  await expect(biz.getByRole("list", { name: "Theo ngày" }).getByRole("listitem")).toHaveCount(30);
  await expect(page.getByRole("region", { name: "Máy GPU" })).toContainText("Chưa cấu hình máy GPU");
});
