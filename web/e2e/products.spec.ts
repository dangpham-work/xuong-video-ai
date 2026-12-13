import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, register, workspaceId } from "./helpers";

/** PNG 1×1 đỏ: đủ để Pillow mở và mã hóa lại. */
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==", "base64");

test("san-pham-luu-roi-chon-o-form-tao-video", async ({ page }) => {
  await register(page, newEmail("sanpham"));
  await buyPlan(page);
  const wid = workspaceId(page);

  // Chưa có sản phẩm: form tạo video gợi ý lưu sản phẩm.
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await expect(page.getByRole("link", { name: "Lưu sản phẩm" })).toBeVisible();

  await page.goto(`/w/${wid}/san-pham`);
  await expect(page.getByRole("heading", { name: "Sản phẩm", exact: true })).toBeVisible();
  await expect(page.getByText("Shop chưa có sản phẩm nào.")).toBeVisible();
  await page.getByRole("button", { name: "Thêm sản phẩm" }).click();
  await page.getByLabel("Tên sản phẩm").fill("Áo thun cotton Mộc An");
  await page.getByLabel("Giá bán & khuyến mãi").fill("159k, mua 2 tặng 1");
  await page.getByLabel("Điểm nổi bật (mỗi dòng một ý)").fill("Vải mát\nKhông xù lông");
  await page.getByRole("button", { name: "Lưu sản phẩm" }).click();
  await expect(page.getByRole("status")).toHaveText("Đã lưu. Thêm ảnh sản phẩm bên dưới.");

  // File giả dạng ảnh bị từ chối, ảnh thật thì hiện ngay.
  await page.getByLabel("File ảnh sản phẩm").setInputFiles({ name: "a.png", mimeType: "image/png", buffer: Buffer.from("khong phai anh") });
  await expect(page.getByText("File không phải ảnh hợp lệ")).toBeVisible();
  await page.getByLabel("File ảnh sản phẩm").setInputFiles({ name: "a.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByAltText("Ảnh 1")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("list", { name: "Danh sách sản phẩm" })).toContainText("1 ảnh");

  // Form tạo video: chọn sản phẩm thì các ô tự điền, vẫn sửa được; không tải clip thì dùng ảnh sản phẩm.
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await page.getByLabel("Sản phẩm đã lưu").selectOption({ label: "Áo thun cotton Mộc An" });
  await expect(page.getByLabel("Tên sản phẩm")).toHaveValue("Áo thun cotton Mộc An");
  await expect(page.getByLabel("Giá bán & khuyến mãi")).toHaveValue("159k, mua 2 tặng 1");
  await expect(page.getByLabel("Điểm nổi bật của sản phẩm (mỗi dòng một ý)")).toHaveValue("Vải mát\nKhông xù lông");
  await expect(page.getByRole("list", { name: "Ảnh của sản phẩm" }).getByRole("img")).toHaveCount(1);
  await page.getByLabel("Giá bán & khuyến mãi").fill("149k hôm nay");
  await page.getByRole("button", { name: "Viết kịch bản" }).click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]{36}$/);

  // Xóa sản phẩm không ảnh hưởng video đã tạo.
  const jobUrl = page.url();
  await page.goto(`/w/${wid}/san-pham`);
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Xóa Áo thun cotton Mộc An" }).click();
  await expect(page.getByText("Shop chưa có sản phẩm nào.")).toBeVisible();
  const jid = jobUrl.match(/\/jobs\/([0-9a-f-]{36})/)![1];
  const job = await page.request.get(`/api/app/w/${wid}/jobs/${jid}`);
  expect(job.status()).toBe(200);
  expect((await job.json()).inputs.price).toBe("149k hôm nay");
});
