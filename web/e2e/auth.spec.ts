import { expect, test } from "@playwright/test";

import { PASSWORD, newEmail, register } from "./helpers";

test("dang-ky-roi-vao-trang-chu", async ({ page }) => {
  await register(page, newEmail("dk"), "Shop Áo Thun");
  await expect(page.getByRole("heading", { name: "Shop Áo Thun" })).toBeVisible();
  await expect(page.getByText("0 credit")).toBeVisible();
});

test("dang-nhap-sai-thay-thong-bao-tieng-viet", async ({ page }) => {
  const email = newEmail("sai");
  await register(page, email);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page).toHaveURL(/\/dang-nhap$/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Mật khẩu").fill(PASSWORD + "x");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  // Next tự có một role="alert" (đọc tên trang cho trình đọc màn hình); lấy alert của form.
  await expect(page.locator("form").getByRole("alert")).toHaveText("Email hoặc mật khẩu không đúng");
  await page.getByLabel("Mật khẩu").fill(PASSWORD);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page).toHaveURL(/\/w\/[0-9a-f-]{36}$/);
});

test("doi-workspace", async ({ page }) => {
  await register(page, newEmail("ws"), "Shop Một");
  const first = page.url();
  await page.getByLabel("Shop đang làm").selectOption({ label: "+ Thêm shop" });
  await page.getByLabel("Tên shop mới").fill("Shop Hai");
  await page.getByRole("button", { name: "Thêm shop" }).click();
  await expect(page.getByRole("heading", { name: "Shop Hai" })).toBeVisible();
  expect(page.url()).not.toBe(first);
  await page.getByLabel("Shop đang làm").selectOption({ label: "Shop Một" });
  await expect(page).toHaveURL(first);
  await expect(page.getByRole("heading", { name: "Shop Một" })).toBeVisible();
});

test("chua-dang-nhap-bi-chuyen-ve-dang-nhap", async ({ page }) => {
  await page.goto("/w/00000000-0000-0000-0000-000000000000");
  await expect(page).toHaveURL(/\/dang-nhap$/);
});
