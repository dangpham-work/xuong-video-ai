import { expect, test } from "@playwright/test";

import { buyPlan, newEmail, register, workspaceId } from "./helpers";

test("goi-khoi-dau-chua-tao-duoc-khoa", async ({ page }) => {
  await register(page, newEmail("api-khoi-dau"));
  await buyPlan(page, "tron_goi_khoi_dau");
  await page.getByRole("link", { name: "API & MCP" }).click();
  await expect(page.getByText("API chỉ có ở gói Bán chạy")).toBeVisible();
  await expect(page.getByLabel("Tên khóa mới")).toHaveCount(0);
});

test("tao-khoa-hien-mot-lan-roi-thu-hoi", async ({ page }) => {
  await register(page, newEmail("api-ban-chay"));
  await buyPlan(page, "tron_goi_ban_chay");
  await page.goto(`/w/${workspaceId(page)}/api`);

  await page.getByLabel("Tên khóa mới").fill("Máy chủ shop");
  await page.getByRole("button", { name: "Tạo khóa mới" }).click();
  const dialog = page.getByRole("dialog", { name: 'Đã tạo khóa "Máy chủ shop"' });
  const secret = (await dialog.getByTestId("khoa-moi").textContent()) ?? "";
  expect(secret).toMatch(/^xv_live_[\w-]{32}$/);
  // Chưa xác nhận đã cất khóa thì chưa đóng được.
  await expect(dialog.getByRole("button", { name: "Xong, đóng lại" })).toBeDisabled();
  await dialog.getByLabel("Tôi đã cất khóa ở nơi an toàn").check();
  await dialog.getByRole("button", { name: "Xong, đóng lại" }).click();

  // Gọi API thật bằng khóa vừa tạo (qua rewrite /api/open của Next), rồi thấy lượt gọi trên trang.
  const auth = { Authorization: `Bearer ${secret}` };
  const balance = await page.request.get("/api/open/v1/balance", { headers: auth });
  expect(balance.status()).toBe(200);
  expect((await balance.json()).plan_id).toBe("tron_goi_ban_chay");

  await page.reload();
  await expect(page.getByRole("list", { name: "Lượt gọi API gần đây" }).getByText("/balance")).toBeVisible();
  const list = page.getByRole("list", { name: "Khóa API" });
  await expect(list.getByText("Máy chủ shop")).toBeVisible();
  await expect(list.getByText(`…${secret.slice(-4)}`)).toBeVisible();
  await expect(page.getByText(secret)).toHaveCount(0);

  await page.getByRole("button", { name: "Thu hồi khóa Máy chủ shop" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Thu hồi khóa" }).click();
  await expect(list.getByText("Đã thu hồi")).toBeVisible();
  const revoked = await page.request.get("/api/open/v1/balance", { headers: auth });
  expect(revoked.status()).toBe(401);
  expect((await revoked.json()).error.code).toBe("invalid_api_key");
});

test("khoa-bi-mat-webhook-hien-va-doi", async ({ page }) => {
  await register(page, newEmail("api-webhook"));
  await buyPlan(page, "tron_goi_ban_chay");
  await page.goto(`/w/${workspaceId(page)}/api`);
  await page.getByRole("navigation", { name: "Nhà phát triển" }).getByRole("link", { name: "Webhook" }).click();

  const box = page.getByTestId("khoa-webhook");
  await expect(box).toContainText("whsec_••••");
  await page.getByRole("button", { name: "Hiện" }).click();
  await expect(box).toHaveText(/^whsec_[\w-]{43}$/);
  const first = await box.textContent();
  await page.getByRole("button", { name: "Đổi khóa" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Đổi khóa" }).click();
  await expect(box).not.toHaveText(first ?? "");
  await expect(page.getByText("Lần đổi gần nhất")).toBeVisible();
  await expect(page.getByText("Chưa có lần gửi nào")).toBeVisible();

  // Gửi thử tới địa chỉ nội bộ: máy chủ chặn (SSRF), báo lỗi tiếng Việt, không ghi lần gửi.
  await page.getByLabel("Địa chỉ nhận").fill("https://127.0.0.1/hook");
  await page.getByRole("button", { name: "Gửi sự kiện thử" }).click();
  await expect(page.getByText("Địa chỉ trỏ vào mạng nội bộ, không gửi được.")).toBeVisible();
  await expect(page.getByText("Chưa có lần gửi nào")).toBeVisible();
});

test("tai-lieu-api-cong-khai-doc-gia-tu-may-chu", async ({ page }) => {
  await page.goto("/api-docs");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("một khóa API");
  const prices = page.getByRole("list", { name: "Giá credit" });
  await expect(prices.getByText("ban_hang_tu_clip")).toBeVisible();
  await page.getByRole("tab", { name: "Python" }).click();
  await expect(page.getByText("import json, os, time, uuid, requests")).toBeVisible();
  await expect(page.getByRole("list", { name: "Endpoint" }).getByRole("listitem")).toHaveCount(10);
  await expect(page.getByText("Bản xem trước")).toHaveCount(0);
  // Hai tài liệu cho trợ lý AI mở được thật.
  expect((await page.request.get("/llms.txt")).status()).toBe(200);
  const spec = await page.request.get("/api/open/v1/openapi.json");
  expect(Object.keys((await spec.json()).paths)).toContain("/api/open/v1/jobs");
});

test("may-chu-mcp-qua-web", async ({ page }) => {
  await register(page, newEmail("mcp"));
  await buyPlan(page, "tron_goi_ban_chay");
  const wid = workspaceId(page);
  const made = await page.request.post(`/api/app/w/${wid}/api-keys`, { data: { name: "Trợ lý" } });
  expect(made.status()).toBe(201);
  const secret = (await made.json()).secret as string;
  const call = (body: object) => page.request.post("/mcp", {
    headers: { Authorization: `Bearer ${secret}`, Accept: "application/json, text/event-stream" }, data: body });

  const init = await call({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } });
  expect((await init.json()).result.serverInfo.name).toBe("xuong-video-ai");
  const list = await (await call({ jsonrpc: "2.0", id: 2, method: "tools/list" })).json();
  expect(list.result.tools.map((t: { name: string }) => t.name)).toEqual(["get_balance", "list_recipes", "create_video_job", "get_job"]);
  const bal = await (await call({ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "get_balance", arguments: {} } })).json();
  expect(bal.result.structuredContent.plan_id).toBe("tron_goi_ban_chay");
  const noKey = await page.request.post("/mcp", { data: { jsonrpc: "2.0", id: 4, method: "tools/list" } });
  expect(noKey.status()).toBe(401);
});
