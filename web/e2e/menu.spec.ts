import { expect, test } from "@playwright/test";

import { newEmail, register } from "./helpers";

const ALL = ["Tổng quan", "Tạo video", "Hàng loạt", "Thư viện", "Sản phẩm", "Giọng đọc", "Ví credit", "Cài đặt shop", "API & MCP"];

test.describe("dien-thoai-390", () => {
  test.use({ viewport: { width: 390, height: 844 } });
  test("thanh-duoi-va-muc-them", async ({ page }) => {
    await register(page, newEmail("menu390"));
    await expect(page.getByRole("navigation", { name: "Ứng dụng" })).toBeHidden();
    const bar = page.getByRole("navigation", { name: "Menu chính" });
    await expect(bar.getByRole("link")).toHaveText(["Tổng quan", "Tạo video", "Thư viện", "Ví credit"]);
    await expect(bar.getByRole("link", { name: "Tổng quan" })).toHaveAttribute("aria-current", "page");
    await bar.getByRole("button", { name: "Thêm mục" }).click();
    const sheet = page.getByRole("dialog", { name: "Các mục khác" });
    await expect(sheet.getByRole("link")).toHaveText(["Hàng loạt", "Sản phẩm", "Giọng đọc", "Cài đặt shop", "API & MCP"]);
    await sheet.getByRole("link", { name: "Giọng đọc" }).click();
    await expect(page.getByRole("heading", { name: "Giọng đọc" })).toBeVisible();
    await expect(sheet).toHaveCount(0);
    // Không có chữ hay nút nào tràn ngang màn hình.
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  });
});

test.describe("may-tinh-1440", () => {
  test.use({ viewport: { width: 1440, height: 900 }, isMobile: false, hasTouch: false });
  test("menu-tren-du-muc", async ({ page }) => {
    await register(page, newEmail("menu1440"));
    await expect(page.getByRole("navigation", { name: "Menu chính" })).toBeHidden();
    const top = page.getByRole("navigation", { name: "Ứng dụng" });
    await expect(top.getByRole("link")).toHaveText(ALL);
    await top.getByRole("link", { name: "Thư viện" }).click();
    await expect(top.getByRole("link", { name: "Thư viện" })).toHaveAttribute("aria-current", "page");
  });
});
