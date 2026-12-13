import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, register, workspaceId } from "./helpers";

test("thiet-lap-4-buoc-thoat-giua-chung-vao-lai-dung-buoc", async ({ page }) => {
  await register(page, newEmail("thietlap"));
  await buyPlan(page, "tu_khoa_khoi_dau");
  const wid = workspaceId(page);
  await page.goto(`/w/${wid}`);
  const card = page.getByRole("region", { name: "Thiết lập shop" });
  await expect(card).toContainText("xong 0/4 bước");
  await card.getByRole("link", { name: "Tiếp tục thiết lập" }).click();

  await expect(page.getByRole("heading", { name: "Bước 1/4: Thông tin shop" })).toBeVisible();
  await page.getByRole("button", { name: "Lưu và tiếp tục" }).click();
  await expect(page.getByText("Hãy chọn ngành hàng")).toBeVisible();
  await page.getByLabel("Tên shop").fill("Mộc An Store");
  await page.getByLabel("Ngành hàng").selectOption("Thời trang");
  await page.getByRole("button", { name: "Lưu và tiếp tục" }).click();
  await expect(page.getByRole("heading", { name: "Bước 2/4: Sản phẩm đầu tiên" })).toBeVisible();

  // Thoát giữa chừng: vào lại thì tiếp đúng bước 2.
  await page.goto(`/w/${wid}`);
  await expect(page.getByRole("region", { name: "Thiết lập shop" })).toContainText("xong 1/4 bước");
  await page.goto(`/w/${wid}/thiet-lap`);
  await expect(page.getByRole("heading", { name: "Bước 2/4: Sản phẩm đầu tiên" })).toBeVisible();

  await page.getByLabel("Tên sản phẩm").fill("Áo thun cotton");
  await page.getByLabel("Giá bán & khuyến mãi").fill("199k");
  await page.getByRole("button", { name: "Lưu sản phẩm" }).click();
  await expect(page.getByRole("heading", { name: "Bước 3/4: Giọng đọc" })).toBeVisible();
  await page.getByLabel("Giọng đọc mặc định").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Dùng giọng này" }).click();

  await expect(page.getByRole("heading", { name: "Bước 4/4: Khóa AI" })).toBeVisible();
  await page.getByRole("button", { name: "Bỏ qua bước này" }).click();
  await expect(page.getByRole("heading", { name: "Xong phần bạn chọn" })).toBeVisible();
  await expect(page.getByText("Còn 1 bước bỏ qua")).toBeVisible();

  // Sản phẩm đã lưu thật, giọng thành giọng mặc định của shop.
  await page.goto(`/w/${wid}/san-pham`);
  await expect(page.getByText("Áo thun cotton")).toBeVisible();

  // Máy tính 1440 px: vào lại màn thiết lập thì ở đúng bước còn thiếu (khóa AI).
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`/w/${wid}/thiet-lap`);
  await expect(page.getByRole("heading", { name: "Bước 4/4: Khóa AI" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Khóa AI của shop" })).toBeVisible();

  // "Để sau" ẩn thẻ nhắc ở Tổng quan.
  await page.goto(`/w/${wid}`);
  await page.getByRole("region", { name: "Thiết lập shop" }).getByRole("button", { name: "Để sau" }).click();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Hôm nay làm video gì?" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Thiết lập shop" })).toHaveCount(0);
});

test("goi-tron-goi-chi-3-buoc", async ({ page }) => {
  await register(page, newEmail("baBuoc"));
  await buyPlan(page);
  await page.goto(`/w/${workspaceId(page)}/thiet-lap`);
  await expect(page.getByRole("heading", { name: "Bước 1/3: Thông tin shop" })).toBeVisible();
});
