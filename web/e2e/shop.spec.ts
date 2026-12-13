import { expect, test } from "@playwright/test";

import { newEmail, register, workspaceId } from "./helpers";

/** PNG 1×1 đỏ: đủ để Pillow mở và mã hóa lại. */
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==", "base64");

test("ho-so-shop-luu-logo-mau-va-mac-dinh-vao-form", async ({ page }) => {
  await register(page, newEmail("hoso"));
  const wid = workspaceId(page);
  await page.goto(`/w/${wid}/shop`);
  await expect(page.getByRole("heading", { name: "Hồ sơ shop" })).toBeVisible();

  // File giả dạng ảnh bị từ chối.
  await page.getByLabel("File logo").setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: Buffer.from("khong phai anh") });
  await expect(page.getByText("File không phải ảnh hợp lệ")).toBeVisible();
  await page.getByLabel("File logo").setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByAltText("Logo hiện tại")).toBeVisible();

  await page.getByLabel("Tên shop").fill("Mộc An Store");
  await page.getByLabel("Ngành hàng").selectOption("Thời trang");
  await page.locator("#accent").fill("#ff5722");
  await page.getByLabel("Câu kêu gọi cuối video").fill("Ghé Mộc An, freeship đơn từ 99k!");
  await page.getByLabel("Kiểu dựng mặc định").selectOption({ label: "Review chân thật" });
  await page.getByRole("button", { name: "Lưu hồ sơ" }).click();
  await expect(page.getByRole("status")).toHaveText("Đã lưu hồ sơ shop.");

  await page.reload();
  await expect(page.locator("#accent")).toHaveValue("#FF5722");
  await expect(page.getByLabel("Câu kêu gọi cuối video")).toHaveValue("Ghé Mộc An, freeship đơn từ 99k!");
  await expect(page.getByLabel("Shop đang làm")).toContainText("Mộc An Store");

  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await expect(page.getByLabel("Phong cách dựng")).toHaveValue("review_chan_that");

  // Màu sai dạng: báo lỗi ngay ô đó.
  await page.goto(`/w/${wid}/shop`);
  await page.locator("#accent").fill("đỏ");
  await page.getByRole("button", { name: "Lưu hồ sơ" }).click();
  await expect(page.getByText("Màu phải có dạng #RRGGBB")).toBeVisible();
});
