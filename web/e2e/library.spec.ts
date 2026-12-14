import { expect, test, type Page } from "@playwright/test";

import { CLIP, JOB_TIMEOUT, buyPlan, fillSalesForm, newEmail, register, skipReview, workspaceId } from "./helpers";

test.setTimeout(JOB_TIMEOUT * 2 + 60_000);

async function makeVideo(page: Page, wid: string, name: string) {
  await page.goto(`/w/${wid}/tao/ban_hang_tu_clip`);
  await fillSalesForm(page);
  await page.getByLabel("Tên sản phẩm").fill(name);
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
}

test("thu-vien-tim-loc-xoa", async ({ page }) => {
  await register(page, newEmail("thuvien"));
  await buyPlan(page);
  const wid = workspaceId(page);
  await makeVideo(page, wid, "Áo thun cotton");
  await makeVideo(page, wid, "Son lì số 5");

  await page.getByRole("link", { name: "Thư viện" }).click();
  await expect(page.getByRole("heading", { name: "Thư viện video" })).toBeVisible();
  const grid = page.getByRole("list", { name: "Các video" });
  await expect(grid.getByRole("listitem")).toHaveCount(2);
  await page.getByLabel("Tìm theo tên sản phẩm").fill("son lì");
  await expect(grid.getByRole("listitem")).toHaveCount(1);
  await expect(grid).toContainText("Son lì số 5");
  await page.getByLabel("Tìm theo tên sản phẩm").fill("");
  await page.getByRole("button", { name: "Sắp hết hạn" }).click();
  await expect(grid.getByRole("listitem")).toHaveCount(0); // video mới tạo còn 30 ngày
  await page.getByRole("button", { name: "Tất cả" }).click();
  await expect(grid.getByRole("listitem")).toHaveCount(2);

  await page.getByRole("button", { name: "Chọn nhiều" }).click();
  await page.getByRole("checkbox", { name: "Áo thun cotton" }).click();
  await expect(page.getByText("Đã chọn 1 video.")).toBeVisible();
  await page.getByRole("button", { name: "Xóa", exact: true }).click();
  await page.getByRole("button", { name: "Xóa hẳn" }).click();
  await expect(grid.getByRole("listitem")).toHaveCount(1);
  await expect(grid).not.toContainText("Áo thun cotton");

  // Trang Tổng quan: video mới xong có ảnh bìa và giá.
  await page.getByRole("link", { name: "Tổng quan" }).click();
  await expect(page.getByRole("region", { name: "Video mới xong" })).toContainText("Son lì số 5");
});

test("tong-quan-chon-clip-mo-form", async ({ page }) => {
  await register(page, newEmail("tongquan"));
  await buyPlan(page);
  await expect(page.getByRole("heading", { name: "Hôm nay làm video gì?" })).toBeVisible();
  await page.getByLabel("Chọn clip từ máy").setInputFiles(CLIP);
  await expect(page.getByRole("heading", { name: "Video bán hàng từ clip thật" })).toBeVisible();
  const count = await page.getByLabel("Clip hoặc ảnh sản phẩm").evaluate((el) => (el as HTMLInputElement).files?.length ?? 0);
  expect(count).toBe(1);

  await page.getByRole("link", { name: "Tổng quan" }).click();
  await page.getByLabel("Dán link video của bạn").fill("https://example.com/video.mp4");
  await page.getByRole("button", { name: "Dùng link" }).click();
  await expect(page.getByLabel("Link video nguồn (video bạn có quyền dùng)")).toHaveValue("https://example.com/video.mp4");
  // Chỉ link, không thêm clip: vẫn tạo được video (Đăng chốt 13/12/2026).
  await page.getByLabel("Tên sản phẩm").fill("Áo thun cotton");
  await page.getByLabel("Điểm nổi bật của sản phẩm (mỗi dòng một ý)").fill("Vải mát");
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]{36}$/);
});
