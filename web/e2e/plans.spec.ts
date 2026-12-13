import { expect, test } from "@playwright/test";

import { PASSWORD, mailLink, newEmail, register, sepayWebhook } from "./helpers";

test("tu-trang-gioi-thieu-toi-mo-goi", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Ra video chốt đơn/ })).toBeVisible();
  const prices = page.getByRole("list", { name: "Bảng giá" });
  await expect(prices.getByRole("listitem")).toHaveCount(5); // dùng thử và 4 gói đang bán (Trọn gói, Tự có khóa)
  await expect(prices.getByText("199.000 đ")).toBeVisible();
  await prices.getByRole("link", { name: "Mua Trọn gói Khởi đầu" }).click();
  await page.getByLabel("Email").fill(newEmail("mua"));
  await page.getByLabel("Mật khẩu").fill(PASSWORD);
  await page.getByRole("button", { name: "Tạo tài khoản" }).click();
  await expect(page).toHaveURL(/\/vi$/);
  await expect(page.getByTestId("goi")).toContainText("Chưa có gói");
  await expect(page.getByRole("heading", { name: "Nạp thêm credit" })).toHaveCount(0);
  await page.getByRole("button", { name: /Trọn gói Khởi đầu/ }).click();
  await expect(page.getByRole("img", { name: "Mã QR chuyển khoản" })).toBeVisible();
  await sepayWebhook(page, (await page.getByTestId("ma-nap").textContent())!, 199000);
  await expect(page.getByText("Đã mở gói, cộng 240 credit")).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: "Xong" }).click();
  await expect(page.getByTestId("goi")).toContainText("Trọn gói Khởi đầu, dùng đến");
  await expect(page.getByTestId("so-du")).toHaveText("240");
  // Đã đăng nhập mà mở trang giới thiệu thì vào thẳng shop.
  await page.goto("/");
  await expect(page).toHaveURL(/\/w\/[0-9a-f-]{36}$/);
  await expect(page.getByText(/còn 30 ngày/)).toBeVisible();
});

test("xac-nhan-email-mo-dung-thu-mot-lan", async ({ page }) => {
  const email = newEmail("thu");
  await register(page, email);
  const home = page.url();
  await expect(page.getByText("Xác nhận email để dùng thử miễn phí")).toBeVisible();
  await page.getByRole("button", { name: "Gửi lại thư" }).click();
  await expect(page.getByRole("status")).toContainText("Đã gửi lại thư");
  // Chưa có gói thì form chỉ đường tới chọn gói, không cho tạo.
  await page.goto(`${home}/tao/ban_hang_tu_clip`);
  await expect(page.getByRole("link", { name: "Chọn gói để làm video" })).toBeVisible();
  const link = await mailLink(email, "/xac-nhan-email");
  await page.goto(link);
  await page.getByRole("button", { name: "Xác nhận email" }).click();
  await expect(page.getByRole("status")).toContainText("Gói dùng thử của shop đã mở");
  await page.getByRole("link", { name: "Vào xưởng" }).click();
  await expect(page.getByText(/Dùng thử, dùng đến/)).toBeVisible();
  await expect(page.getByText("15 credit").filter({ visible: true })).toHaveCount(1);
  await page.goto("about:blank");
  await page.goto(link);
  await page.getByRole("button", { name: "Xác nhận email" }).click();
  await expect(page.getByText("Link không đúng, đã dùng hoặc đã hết hạn")).toBeVisible();
});

test("quen-mat-khau-dat-lai-roi-dang-nhap", async ({ page }) => {
  const email = newEmail("quen");
  await register(page, email);
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await page.getByRole("link", { name: "Quên mật khẩu?" }).click();
  await expect(page.getByRole("heading", { name: "Quên mật khẩu" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Gửi link đặt lại" }).click();
  await expect(page.getByText(/thư đặt lại mật khẩu đang trên đường tới/)).toBeVisible();
  await page.goto(await mailLink(email, "/dat-lai-mat-khau"));
  await page.getByLabel("Mật khẩu mới").fill("mat-khau-moi-456");
  await page.getByRole("button", { name: "Đổi mật khẩu" }).click();
  await expect(page.getByRole("status")).toContainText("Đã đổi mật khẩu");
  await page.getByRole("link", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Mật khẩu").fill("mat-khau-moi-456");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page).toHaveURL(/\/w\/[0-9a-f-]{36}$/);
});
