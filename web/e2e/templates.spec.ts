import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, register, workspaceId } from "./helpers";

test("luu-mau-roi-dung-lai", async ({ page }) => {
  await register(page, newEmail("mau"));
  await buyPlan(page);
  const wid = workspaceId(page);
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await page.getByLabel("Tên sản phẩm").fill("Áo thun cotton");
  await page.getByLabel("Phong cách dựng").selectOption("flash_sale");
  await page.getByLabel("Số phiên bản hook muốn tạo").fill("4");
  await page.getByRole("button", { name: "Lưu thành mẫu" }).click();
  await page.getByLabel("Tên mẫu (không lưu clip, chỉ lưu các ô đã điền)").fill("Flash sale áo");
  await page.getByRole("button", { name: "Lưu mẫu" }).click();
  await expect(page.getByRole("status")).toHaveText("Đã lưu mẫu");

  await page.getByRole("link", { name: "Tạo video" }).click();
  const saved = page.getByRole("region", { name: "Dùng lại mẫu đã lưu" });
  await saved.getByRole("link", { name: /Flash sale áo/ }).click();
  await expect(page.getByLabel("Tên sản phẩm")).toHaveValue("Áo thun cotton");
  await expect(page.getByLabel("Phong cách dựng")).toHaveValue("flash_sale");
  await expect(page.getByLabel("Số phiên bản hook muốn tạo")).toHaveValue("4");

  await page.getByRole("link", { name: "Tạo video", exact: true }).click();
  await saved.getByRole("button", { name: "Xóa mẫu Flash sale áo" }).click();
  await expect(saved).toHaveCount(0);
});
