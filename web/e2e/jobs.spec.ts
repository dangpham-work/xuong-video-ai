import { expect, test } from "@playwright/test";

import { fillSalesForm, newEmail, register, topUp } from "./helpers";

async function openSalesForm(page: import("@playwright/test").Page) {
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await expect(page.getByRole("heading", { name: "Video bán hàng từ clip thật" })).toBeVisible();
}

test("tao-job-tu-form-sinh-tu-yaml", async ({ page }) => {
  await register(page, newEmail("job"));
  await topUp(page);
  await page.reload();
  await openSalesForm(page);
  // Form sinh từ inputs của công thức: đủ 6 kiểu ô.
  await expect(page.getByLabel("Clip hoặc ảnh sản phẩm")).toHaveAttribute("type", "file");
  await expect(page.getByLabel("Link video nguồn (tùy chọn, video bạn có quyền dùng)")).toBeVisible();
  await expect(page.getByLabel("Phong cách dựng")).toBeVisible();
  await expect(page.getByLabel("Số phiên bản hook muốn tạo")).toHaveValue("3");
  await expect(page.getByLabel("Tự động cắt khoảng lặng")).toBeChecked();
  await fillSalesForm(page);
  await expect(page.getByText("Video này cần 5 credit")).toBeVisible();
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]{36}$/);
});

test("thay-tien-do-tung-tram", async ({ page }) => {
  await register(page, newEmail("sse"));
  await topUp(page);
  await page.reload();
  await openSalesForm(page);
  await fillSalesForm(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  const wid = page.url().match(/\/w\/([0-9a-f-]{36})/)![1];
  const recipe = await (await page.request.get(`/api/app/w/${wid}/recipes/ban_hang_tu_clip`)).json();
  const steps: number = recipe.steps.length;
  const line = page.getByRole("list", { name: "Tiến độ từng trạm" });
  await expect(line.getByRole("listitem")).toHaveCount(steps);
  await expect(line.getByRole("listitem").filter({ hasText: "Đang chạy" })).toHaveCount(1, { timeout: 10_000 });
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: 30_000 });
  await expect(line.getByRole("listitem").filter({ hasText: "Xong" })).toHaveCount(steps);
});

test("tai-video-ve-may", async ({ page }) => {
  await register(page, newEmail("dl"));
  await topUp(page);
  await page.reload();
  await openSalesForm(page);
  await fillSalesForm(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: 30_000 });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Tải phiên bản 1" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("v1.mp4");
  // Trừ đúng 5 credit sau khi xong (50 nạp vào).
  await page.goto(page.url().replace(/\/jobs\/.*$/, ""));
  await expect(page.getByText("45 credit")).toBeVisible();
});

test("thieu-credit-thay-nut-nap-tien", async ({ page }) => {
  await register(page, newEmail("no"));
  await openSalesForm(page);
  await fillSalesForm(page);
  await expect(page.getByText("Video này cần 5 credit")).toBeVisible();
  await expect(page.getByRole("link", { name: "Nạp thêm credit" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tạo video" })).toHaveCount(0);
});
