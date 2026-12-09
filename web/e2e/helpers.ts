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
