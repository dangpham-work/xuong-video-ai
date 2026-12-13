import { expect, test } from "@playwright/test";

import { STACK, buyPlan, newEmail, register, workspaceId } from "./helpers";

const GOOD = "AIzaSy-khoa-tot-0123456789abcdefWXYZ";
const BAD = "AIzaSy-khoa-hong-0123456789abcdefQQQQ";

test("khoa-ai-cua-shop-kiem-tra-luu-chi-hien-4-ky-tu-cuoi", async ({ page }) => {
  test.skip(STACK, "API thật gọi Gemini; chỉ chạy với API thử có khóa giả");
  await register(page, newEmail("khoaai"));
  await buyPlan(page, "tu_khoa_khoi_dau");
  await page.goto(`/w/${workspaceId(page)}/shop`);
  const panel = page.getByRole("region", { name: "Khóa AI" });
  await expect(panel.getByRole("heading", { name: "Khóa AI của shop" })).toBeVisible();
  await expect(panel.getByText("Chưa có khóa.")).toBeVisible();

  await panel.getByLabel("Khóa AI").fill(BAD);
  await panel.getByRole("button", { name: "Kiểm tra khóa" }).click();
  await expect(panel.getByRole("alert")).toContainText("Khóa chưa dùng được");
  await panel.getByRole("button", { name: "Lưu khóa" }).click();
  await expect(panel.getByRole("alert")).toContainText("Khóa chưa dùng được");

  await panel.getByLabel("Khóa AI").fill(GOOD);
  await panel.getByRole("button", { name: "Kiểm tra khóa" }).click();
  await expect(panel.getByRole("status")).toHaveText("Khóa dùng được.");
  await panel.getByRole("button", { name: "Lưu khóa" }).click();
  await expect(panel.getByText("…WXYZ")).toBeVisible();
  await expect(panel.getByLabel("Khóa mới")).toHaveValue("");

  await page.reload();
  await expect(page.getByRole("region", { name: "Khóa AI" }).getByText("…WXYZ")).toBeVisible();
  expect(await page.content()).not.toContain(GOOD);

  await page.getByRole("region", { name: "Khóa AI" }).getByRole("button", { name: "Xóa khóa" }).click();
  await expect(page.getByRole("region", { name: "Khóa AI" }).getByText("Chưa có khóa.")).toBeVisible();
});

test("goi-tron-goi-khong-hien-o-khoa-ai", async ({ page }) => {
  await register(page, newEmail("tron"));
  await buyPlan(page);
  await page.goto(`/w/${workspaceId(page)}/shop`);
  await expect(page.getByRole("heading", { name: "Hồ sơ shop" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Khóa AI của shop" })).toHaveCount(0);
});
