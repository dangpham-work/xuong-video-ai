import { expect, test } from "@playwright/test";

import { STACK, newEmail, register } from "./helpers";

/** WAV im lặng 4 giây: API thử đã thay bước nghe câu đồng ý (bước đó có test riêng ở pytest). */
function wav(seconds = 4): Buffer {
  const bytes = seconds * 24000 * 2;
  const b = Buffer.alloc(44 + bytes);
  b.write("RIFF", 0); b.writeUInt32LE(36 + bytes, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(24000, 24); b.writeUInt32LE(48000, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(bytes, 40);
  return b;
}

test("them-chon-va-xoa-giong-rieng", async ({ page }) => {
  test.skip(STACK, "stack thật đòi giọng người đọc câu đồng ý");
  await register(page, newEmail("giong"));
  await page.getByRole("link", { name: "Giọng đọc" }).click();
  await expect(page.getByText("Tôi đồng ý cho Xưởng Video AI dùng giọng của tôi")).toBeVisible();
  await page.getByLabel("Tên giọng").fill("Giọng chị Lan");
  await page.getByLabel("File ghi âm").setInputFiles({ name: "ghi-am.wav", mimeType: "audio/wav", buffer: wav() });
  // Chưa tích đồng ý thì không gửi được.
  await page.getByRole("button", { name: "Thêm giọng" }).click();
  await expect(page.getByRole("list", { name: "Giọng riêng" })).toHaveCount(0);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Thêm giọng" }).click();
  await expect(page.getByRole("list", { name: "Giọng riêng" }).getByText("Giọng chị Lan")).toBeVisible();

  const wid = page.url().match(/\/w\/([0-9a-f-]{36})/)![1];
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await expect(page.getByLabel("Giọng đọc", { exact: true })).toHaveValue("vieneu:Trúc Ly");
  await page.getByLabel("Giọng đọc", { exact: true }).selectOption({ label: "Giọng chị Lan" });
  await expect(page.getByLabel("Giọng đọc", { exact: true })).toHaveValue(/^rieng:/);

  await page.goto(`/w/${wid}/giong`);
  await page.getByRole("button", { name: "Xóa giọng Giọng chị Lan" }).click();
  await page.getByRole("button", { name: "Xóa hẳn" }).click();
  await expect(page.getByRole("list", { name: "Giọng riêng" })).toHaveCount(0);
});

test("loc-giong-va-dung-giong-nay", async ({ page }) => {
  test.skip(STACK, "danh sách giọng phụ thuộc máy VieNeu thật");
  await register(page, newEmail("giongmacdinh"));
  await page.getByRole("link", { name: "Giọng đọc" }).click();
  const builtin = page.getByRole("list", { name: "Giọng có sẵn" });
  await expect(builtin.getByText("Trúc Ly")).toBeVisible();
  await expect(builtin.getByText("Nữ, miền Bắc")).toBeVisible();
  await expect(builtin.getByText("Đang dùng")).toHaveCount(1);
  await page.getByRole("button", { name: "Miền Nam", exact: true }).click();
  await expect(builtin.getByText("Trúc Ly")).toHaveCount(0);
  await page.getByRole("button", { name: "Tất cả" }).click();
  await expect(page.getByRole("button", { name: "Nghe thử Trúc Ly" })).toBeEnabled();
  await page.getByRole("button", { name: "Sửa câu" }).click();
  await page.getByLabel("Câu nghe thử").fill("Chào cả nhà");
  await page.getByRole("button", { name: "Xong" }).click();
  await expect(page.getByText("Chào cả nhà")).toBeVisible();
  await page.getByRole("button", { name: "Dùng giọng Ngọc Linh" }).click();
  await expect(builtin.getByRole("listitem").filter({ hasText: "Ngọc Linh" }).getByText("Đang dùng")).toBeVisible();
  await expect(page.getByRole("button", { name: "Dùng giọng Trúc Ly" })).toBeVisible();
});
