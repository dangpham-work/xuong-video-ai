import { expect, test } from "@playwright/test";

import { JOB_TIMEOUT, STACK, buyPlan, fillSalesForm, newEmail, register, skipReview } from "./helpers";

test.setTimeout(JOB_TIMEOUT + 60_000);

test("duyet-kich-ban-truoc-khi-dung", async ({ page }) => {
  // So khớp từng câu của kịch bản giả (FAKE_SCRIPT trong e2e_api.py); stack thật viết kịch bản khác.
  test.skip(STACK, "so khớp nội dung kịch bản giả của API thử");
  await register(page, newEmail("review"));
  await buyPlan(page);
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await fillSalesForm(page);
  await page.getByLabel("Số phiên bản hook muốn tạo").fill("2");
  await expect(page.getByLabel("Duyệt kịch bản trước khi dựng")).toBeChecked();
  await expect(page.getByText("Bạn sẽ duyệt lời trước khi dựng")).toBeVisible();
  await page.getByRole("button", { name: "Viết kịch bản" }).click();

  await expect(page.getByRole("heading", { name: "Duyệt kịch bản" })).toBeVisible({ timeout: JOB_TIMEOUT });
  await expect(page.getByLabel(/^Phiên bản 1/)).toHaveValue("Đừng mua áo khi chưa xem video này");
  await expect(page.getByText("Đọc thành: Giá chỉ một trăm chín mươi chín nghìn.")).toBeVisible();
  // Cụm "tốt nhất" bị soát, bấm Thay thì đổi đúng câu đó.
  const note = page.getByRole("note").filter({ hasText: "tốt nhất" });
  await note.getByRole("button", { name: "Thay" }).click();
  await expect(page.getByLabel("Câu 2")).toHaveValue("Đây là chiếc áo rất đáng thử trong tủ.");
  await page.getByLabel(/^Phiên bản 2/).fill("Mặc cả ngày mà không bí là có thật");
  await expect(page.getByRole("button", { name: "Thêm câu mở đầu" })).toHaveCount(0); // đã đủ 2 bản đã trả credit
  const heard = page.waitForResponse((r) => r.url().endsWith("/voices/preview"));
  await page.getByRole("button", { name: "Nghe cả bài" }).click();
  const preview = await heard;
  expect(preview.status()).toBe(200);
  expect(preview.request().postDataJSON().text).toContain("Giá chỉ");
  await page.getByRole("button", { name: "Dựng video" }).click();

  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
  const wid = page.url().match(/\/w\/([0-9a-f-]{36})/)![1];
  const jid = page.url().match(/\/jobs\/([0-9a-f-]{36})/)![1];
  const job = await (await page.request.get(`/api/app/w/${wid}/jobs/${jid}`)).json();
  expect(job.data.script.hooks[1]).toBe("Mặc cả ngày mà không bí là có thật");
  expect(job.data.script.body[1]).toBe("Đây là chiếc áo rất đáng thử trong tủ.");
});

test("sua-nhanh-video-da-xong", async ({ page }) => {
  await register(page, newEmail("quick"));
  await buyPlan(page);
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await fillSalesForm(page);
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
  await expect(page.getByRole("region", { name: "Nhật ký" })).toContainText("Xong Nhận clip");
  const balance = await (await page.request.get(page.url().replace(/\/w\//, "/api/app/w/").replace(/\/jobs\/.*/, "/wallet"))).json();

  await page.getByRole("button", { name: "Mở trình sửa nhanh" }).click();
  await expect(page.getByRole("heading", { name: "Sửa nhanh" })).toBeVisible();
  await page.getByLabel(/^Phiên bản 1/).fill("Câu mở đầu sau khi sửa");
  await page.getByLabel("Giá và khuyến mãi trên khung giá").fill("149k hôm nay");
  await page.getByRole("button", { name: "Dựng lại video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });

  const jobApi = page.url().replace(/\/w\//, "/api/app/w/");
  const job = await (await page.request.get(jobApi)).json();
  expect(job.data.script.hooks[0]).toBe("Câu mở đầu sau khi sửa");
  expect(job.inputs.price).toBe("149k hôm nay");
  const after = await (await page.request.get(jobApi.replace(/\/jobs\/.*/, "/wallet"))).json();
  expect(after.balance).toBe(balance.balance); // sửa nhanh không trừ thêm credit
});

test("huy-video-dang-dung", async ({ page }) => {
  await register(page, newEmail("cancel"));
  await buyPlan(page);
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await fillSalesForm(page);
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Đang dựng video" })).toBeVisible();
  await page.getByRole("button", { name: "Hủy và hoàn credit" }).click();
  await page.getByRole("button", { name: "Hủy và hoàn credit" }).click(); // xác nhận
  await expect(page.getByRole("heading", { name: "Đã hủy, credit đã hoàn" })).toBeVisible({ timeout: JOB_TIMEOUT });
});

test("trang-video-xong-tai-ca-bo-va-tao-ban-moi", async ({ page }) => {
  await register(page, newEmail("xong"));
  await buyPlan(page);
  await page.getByRole("link", { name: "Tạo video" }).click();
  await page.getByRole("link", { name: /Video bán hàng từ clip thật/ }).click();
  await fillSalesForm(page);
  await page.getByLabel("Số phiên bản hook muốn tạo").fill("2");
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
  await expect(page.getByText(/Lưu đến \d+\/\d+\/\d{4}/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Caption và hashtag" })).toContainText("#thoitrang");
  await expect(page.getByRole("region", { name: "File kèm theo" })).toContainText("subtitles_v1.ass");
  const [zip] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Tải cả 2 video" }).click()]);
  expect(zip.suggestedFilename()).toBe("xuong-video-ao-thun-cotton.zip");

  await page.getByRole("link", { name: "Tạo bản mới từ video này" }).click();
  await expect(page.getByLabel("Tên sản phẩm")).toHaveValue("Áo thun cotton");
  await expect(page.getByText("xưởng dùng lại 1 clip của video đó")).toBeVisible();
  await skipReview(page);
  await page.getByRole("button", { name: "Tạo video" }).click();
  await expect(page.getByRole("heading", { name: "Video đã xong" })).toBeVisible({ timeout: JOB_TIMEOUT });
});
