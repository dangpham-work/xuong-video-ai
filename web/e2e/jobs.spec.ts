import { expect, test } from "@playwright/test";

import { execFileSync } from "node:child_process";

import { JOB_TIMEOUT, STACK, buyPlan, fillSalesForm, mailLink, newEmail, register, skipReview } from "./helpers";

test.setTimeout(JOB_TIMEOUT + 60_000);

async function openSalesForm(page: import("@playwright/test").Page) {
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await expect(page.getByRole("heading", { name: "Video bán hàng từ clip thật" })).toBeVisible();
}

test("tao-job-tu-form-sinh-tu-yaml", async ({ page }) => {
  await register(page, newEmail("job"));
  await buyPlan(page);
  await openSalesForm(page);
  // Form sinh từ inputs của công thức: đủ 6 kiểu ô.
  await expect(page.getByLabel("Clip hoặc ảnh sản phẩm")).toHaveAttribute("type", "file");
  await expect(page.getByLabel("Link video nguồn (tùy chọn, video bạn có quyền dùng)")).toBeVisible();
  await expect(page.getByLabel("Phong cách dựng")).toBeVisible();
  await expect(page.getByLabel("Số phiên bản hook muốn tạo")).toHaveValue("3");
  await expect(page.getByLabel("Tự động cắt khoảng lặng")).toBeChecked();
  await fillSalesForm(page);
  await skipReview(page);
  await expect(page.getByText("Video này cần 5 credit")).toBeVisible();
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]{36}$/);
});

test("thay-tien-do-tung-tram", async ({ page }) => {
  await register(page, newEmail("sse"));
  await buyPlan(page);
  await openSalesForm(page);
  await fillSalesForm(page);
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  const wid = page.url().match(/\/w\/([0-9a-f-]{36})/)![1];
  const recipe = await (await page.request.get(`/api/app/w/${wid}/recipes/ban_hang_tu_clip`)).json();
  const steps: number = recipe.steps.length;
  const line = page.getByRole("list", { name: "Tiến độ từng trạm" });
  await expect(line.getByRole("listitem")).toHaveCount(steps);
  // Stack thật: job có thể phải xếp hàng sau job của test trước (một worker), nên chờ tới lượt.
  await expect(line.getByRole("listitem").filter({ hasText: "Đang chạy" })).toHaveCount(1, { timeout: STACK ? JOB_TIMEOUT : 10_000 });
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
  // Mọi trạm kết thúc bình thường: Xong, hoặc Bỏ qua khi ô tương ứng tắt (vd. chép lời clip gốc).
  await expect(line.getByRole("listitem").filter({ hasText: /(Xong|Bỏ qua)$/ })).toHaveCount(steps);
  await expect(line.getByRole("listitem").filter({ hasText: /(Chờ|Đang chạy|Lỗi)$/ })).toHaveCount(0);
});

test("tai-video-ve-may", async ({ page }) => {
  await register(page, newEmail("dl"));
  await buyPlan(page);
  await openSalesForm(page);
  await fillSalesForm(page);
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Tải phiên bản 1" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("v1.mp4");
  if (STACK) {
    // Nghiệm thu tiêu chí 3: file tải về là video 9:16 1080×1920, có âm thanh.
    const file = await download.path();
    const info = execFileSync("ffprobe", ["-v", "error", "-show_entries", "stream=codec_type,width,height",
      "-of", "csv=p=0", file], { encoding: "utf-8" });
    expect(info).toContain("video,1080,1920");
    expect(info).toContain("audio");
  }
  // Trừ đúng 5 credit sau khi xong (gói kèm 240).
  await page.goto(page.url().replace(/\/jobs\/.*$/, ""));
  await expect(page.getByText("235 credit")).toBeVisible();
});

test("thieu-credit-thay-nut-nap-tien", async ({ page }) => {
  const email = newEmail("no");
  await register(page, email);
  const home = page.url();
  await page.goto(await mailLink(email, "/xac-nhan-email")); // dùng thử: 15 credit
  await page.getByRole("button", { name: "Xác nhận email" }).click();
  await expect(page.getByRole("status")).toContainText("Gói dùng thử của shop đã mở");
  await page.goto(home);
  await openSalesForm(page);
  await fillSalesForm(page);
  await skipReview(page);
  await page.getByLabel("Số phiên bản hook muốn tạo").fill("5");
  await expect(page.getByText("Video này cần 25 credit")).toBeVisible();
  await expect(page.getByRole("link", { name: "Nạp thêm credit" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tạo video" })).toHaveCount(0);
});
