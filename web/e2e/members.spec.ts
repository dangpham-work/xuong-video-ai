import { expect, test } from "@playwright/test";

import { mailLink, newEmail, register, workspaceId } from "./helpers";

test("moi-thanh-vien-chi-xem", async ({ page, browser }) => {
  await register(page, newEmail("chushop"), "Shop Mời Người");
  const wid = workspaceId(page);
  await page.getByRole("link", { name: "Cài đặt shop" }).click();
  await page.getByLabel("Phông chữ phụ đề").selectOption("Charm");
  await page.getByLabel("Từ khóa dễ bị sàn quét").selectOption("canh_bao");
  await page.getByRole("button", { name: "Lưu hồ sơ" }).click();
  await expect(page.getByText("Đã lưu hồ sơ shop.")).toBeVisible();

  const guest = newEmail("xem");
  await page.getByLabel("Email người được mời").fill(guest);
  await page.getByLabel("Vai trò", { exact: true }).selectOption("viewer");
  await page.getByRole("button", { name: "Mời qua email" }).click();
  const members = page.getByRole("region", { name: "Thành viên" });
  await expect(members.getByText("Chờ nhận lời mời · Chỉ xem và tải")).toBeVisible();

  // Người được mời mở link khi chưa đăng nhập, đăng ký bằng đúng email rồi vào thẳng shop.
  const link = await mailLink(guest, "/moi");
  const ctx = await browser.newContext();
  const other = await ctx.newPage();
  await other.goto(link);
  await expect(other.getByText("Đăng nhập, hoặc tạo tài khoản, bằng đúng email nhận lời mời")).toBeVisible();
  await other.getByRole("link", { name: "Tạo tài khoản" }).click();
  await register(other, guest); // đăng ký xong được đưa về /moi rồi vào shop được mời
  await expect(other).toHaveURL(new RegExp(`/w/${wid}$`));
  const created = await other.request.post(`/api/app/w/${wid}/templates`,
    { data: { name: "x", recipe_id: "ban_hang_tu_clip", inputs: {} } });
  expect(created.status()).toBe(403);
  await ctx.close();

  // Mẫu tạo video lấy chế độ từ khóa mặc định của shop.
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await expect(page.getByLabel("Từ khóa dễ bị sàn quét")).toHaveValue("canh_bao");
  await page.goto(`/w/${wid}/shop`);
  await expect(members.getByText(guest)).toBeVisible();
  await members.getByRole("button", { name: `Gỡ ${guest}` }).click();
  await expect(members.getByText(guest)).toHaveCount(0);
});
