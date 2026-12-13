import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, register, workspaceId } from "./helpers";

/** PNG 1×1 đỏ. */
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==", "base64");
const CSV = "Tên sản phẩm,Giá,Điểm nổi bật\nÁo thun cotton,199k,Vải mát | Form rộng\nSon lì số 5,129k,Lên màu chuẩn\n";

test("hang-loat-nhap-excel-roi-chay", async ({ page }) => {
  await register(page, newEmail("hangloat"));
  await buyPlan(page);
  const wid = workspaceId(page);
  await page.getByRole("link", { name: "Hàng loạt" }).click();
  await expect(page.getByRole("heading", { name: "Sản xuất hàng loạt" })).toBeVisible();
  await page.getByLabel("Nhập từ Excel").setInputFiles({ name: "sp.csv", mimeType: "text/csv", buffer: Buffer.from(CSV) });
  await expect(page.getByRole("status")).toContainText("Đã thêm 2 sản phẩm");
  const list = page.getByRole("list", { name: "Sản phẩm" });
  await expect(list.getByText("Thiếu clip")).toHaveCount(2);

  // Thêm ảnh cho một sản phẩm rồi tải lại: dòng đó sẵn sàng.
  const products = await (await page.request.get(`/api/app/w/${wid}/products`)).json();
  const ao = products.products.find((p: { name: string }) => p.name === "Áo thun cotton");
  await page.request.post(`/api/app/w/${wid}/products/${ao.id}/images`, { multipart: { file: { name: "a.png", mimeType: "image/png", buffer: PNG } } });
  await page.reload();
  await expect(list.getByText("Sẵn sàng")).toHaveCount(1);
  await page.getByLabel("Kiểu dựng của Áo thun cotton").selectOption("flash_sale");
  await expect(page.getByText(/Đã chọn 1 trên 1 sản phẩm có ảnh\. 3 video, 15 credit/)).toBeVisible();
  await page.getByRole("button", { name: "Chạy 1 sản phẩm" }).click();
  await list.getByRole("link", { name: "Đã tạo, xem tiến độ" }).click();
  await expect(page).toHaveURL(/\/jobs\/[0-9a-f-]{36}$/);
  const job = await (await page.request.get(page.url().replace(/\/w\//, "/api/app/w/"))).json();
  expect(job.inputs.template_style).toBe("flash_sale");
  expect(job.inputs.product_name).toBe("Áo thun cotton");
});
