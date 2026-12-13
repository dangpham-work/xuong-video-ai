"""Nghiệm thu API đối tác, MCP và gói Tự có khóa trên stack Docker đang chạy (Kế hoạch 4 T4.8, Kế hoạch 5 T5.8).

Chạy với stack bật bằng `docker compose up -d` và `.env` có `XVAI_SEPAY_API_KEY` (webhook Sepay giả lập):

    uv run python scripts/xvai/nghiem_thu_api.py --base http://127.0.0.1:3000 --sepay-key <khóa> \
        --compose-project <tên project compose> --clip test/resources/xvai/clip-1.mp4

In từng tiêu chí ĐẠT/TRƯỢT, mã thoát 0 khi mọi tiêu chí đạt. Không in khóa API hay khóa bí mật.
Tiêu chí 4 của Kế hoạch 5 (webhook tới địa chỉ thật) kiểm bằng test tự động: stack máy mình chặn địa chỉ nội bộ.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

import requests

PASSWORD = "mat-khau-nghiem-thu-123"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"[{'ĐẠT' if ok else 'TRƯỢT'}] {name}{': ' + detail if detail else ''}", flush=True)
    return ok


class Shop:
    def __init__(self, base: str, tag: str):
        self.base = base
        self.s = requests.Session()
        self.email = f"nt-{tag}-{uuid.uuid4().hex[:6]}@vidu.vn"
        r = self.s.post(f"{base}/api/app/auth/register", json={"email": self.email, "password": PASSWORD})
        r.raise_for_status()
        self.wid = r.json()["workspaces"][0]["id"]

    def app(self, method: str, path: str, **kw) -> requests.Response:
        return self.s.request(method, f"{self.base}/api/app/w/{self.wid}{path}", **kw)


def buy(shop: Shop, plan: str, sepay_key: str) -> dict:
    order = shop.app("POST", "/plan-orders", json={"plan_id": plan}).json()
    r = requests.post(f"{shop.base}/api/app/webhooks/sepay", headers={"Authorization": f"Apikey {sepay_key}"},
                      json={"id": int(time.time() * 1000), "transferType": "in", "transferAmount": order["amount_vnd"],
                            "content": f"CHUYEN TIEN {order['code']}", "gateway": "TEST", "accountNumber": "0"})
    r.raise_for_status()
    return shop.s.get(f"{shop.base}/api/app/auth/me").json()["workspaces"][0]


def open_api(base: str, secret: str, method: str, path: str, **kw) -> requests.Response:
    headers = kw.pop("headers", {}) | {"Authorization": f"Bearer {secret}"}
    return requests.request(method, f"{base}/api/open/v1{path}", headers=headers, timeout=60, **kw)


def wait_job(get, timeout: float) -> dict:
    end = time.time() + timeout
    while True:
        body = get()
        if body.get("status") in ("succeeded", "failed", "done") or time.time() > end:
            return body
        time.sleep(5)


def sql(project: str, statement: str) -> None:
    subprocess.run(["docker", "compose", "-p", project, "exec", "-T", "postgres", "psql", "-U", "xvai", "-d", "xvai",
                    "-c", statement], check=True, capture_output=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3000")
    ap.add_argument("--sepay-key", required=True)
    ap.add_argument("--compose-project", required=True)
    ap.add_argument("--clip", default="test/resources/xvai/clip-1.mp4")
    ap.add_argument("--job-timeout", type=float, default=900)
    args = ap.parse_args()
    base, clip = args.base.rstrip("/"), Path(args.clip)

    # --- Kế hoạch 5: API đối tác ------------------------------------------------------------------
    a = Shop(base, "a")
    ws = buy(a, "tron_goi_ban_chay", args.sepay_key)
    check("K4-1 mua gói qua webhook: gói mở, credit cộng", ws["plan_active"] and ws["balance"] == 650,
          f"{ws['plan_name']}, {ws['balance']} credit")
    r = a.app("POST", "/api-keys", json={"name": "Máy chủ nghiệm thu"})
    secret = r.json()["secret"]
    listed = a.app("GET", "/api-keys").text
    check("K5-1 tạo khóa API, web chỉ hiện khóa một lần", r.status_code == 201 and secret not in listed)

    fields = {"recipe_id": "ban_hang_tu_clip",
              "inputs": json.dumps({"product_name": "Áo thun cotton", "highlights": "Mát\nForm rộng",
                                    "variants": 1, "duration": 15}, ensure_ascii=False)}
    idem = {"Idempotency-Key": f"nghiem-thu-{uuid.uuid4().hex[:8]}"}
    jobs = []
    for _ in range(2):
        with clip.open("rb") as f:
            jobs.append(open_api(base, secret, "POST", "/jobs", data=fields, headers=idem,
                                 files=[("clips", (clip.name, f, "video/mp4"))]))
    bal = open_api(base, secret, "GET", "/balance").json()["balance"]
    same = jobs[0].status_code == 202 and jobs[0].json()["job_id"] == jobs[1].json()["job_id"]
    check("K5-3 gửi lại cùng Idempotency-Key: một job, trừ credit một lần", same and bal < 650,
          f"job {jobs[0].json().get('job_id', '?')[:8]}…, số dư {bal}")
    jid = jobs[0].json()["job_id"]
    done = wait_job(lambda: open_api(base, secret, "GET", f"/jobs/{jid}").json(), args.job_timeout)
    mp4 = next((f for f in done.get("files", []) if f["name"].endswith(".mp4")), None)
    data = open_api(base, secret, "GET", f"/jobs/{jid}/files/{mp4['name']}").content if mp4 else b""
    check("K5-2 tạo job bằng khóa, hỏi trạng thái, tải MP4", done.get("status") == "succeeded" and data[4:8] == b"ftyp",
          f"trạng thái {done.get('status')}, {len(data) // 1024} KB")

    b = Shop(base, "b")
    buy(b, "tron_goi_ban_chay", args.sepay_key)
    secret_b = b.app("POST", "/api-keys", json={"name": "B"}).json()["secret"]
    r = open_api(base, secret_b, "GET", f"/jobs/{jid}")
    check("K5-6 khóa shop B đọc job shop A: 404", r.status_code == 404, r.json().get("error", {}).get("code", ""))

    r = open_api(base, "xvai_sai_hoan_toan", "GET", "/balance")
    wrong = r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"
    key_b = b.app("GET", "/api-keys").json()["keys"][0]["id"]
    b.app("DELETE", f"/api-keys/{key_b}")
    r2 = open_api(base, secret_b, "GET", "/balance")
    revoked = r2.status_code == 401
    sql(args.compose_project, f"UPDATE workspaces SET plan_expires_at = now() - interval '1 day' WHERE id = '{a.wid}'")
    r3 = open_api(base, secret, "GET", "/balance")
    expired = r3.status_code == 402 and r3.json()["error"]["code"] == "plan_expired"
    check("K5-5 khóa sai 401, khóa thu hồi 401, gói hết hạn 402", wrong and revoked and expired,
          f"{r.status_code}/{r2.status_code}/{r3.status_code}")
    r4 = a.app("GET", f"/jobs/{jid}/files/{mp4['name']}") if mp4 else None
    check("K4-5 gói hết hạn vẫn tải được video cũ", r4 is not None and r4.status_code == 200)
    sql(args.compose_project, f"UPDATE workspaces SET plan_expires_at = now() + interval '30 day' WHERE id = '{a.wid}'")

    # --- MCP --------------------------------------------------------------------------------------
    def mcp(method: str, params: dict | None = None) -> dict:
        r = requests.post(f"{base}/mcp", headers={"Authorization": f"Bearer {secret}"},
                          json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, timeout=60)
        return r.json()

    init = mcp("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "nghiem-thu", "version": "1"}})
    tools = {t["name"] for t in mcp("tools/list").get("result", {}).get("tools", [])}
    call = mcp("tools/call", {"name": "get_balance", "arguments": {}}).get("result", {})
    check("K5 đợt 2 MCP: initialize, tools/list đủ 4 tool, gọi get_balance",
          "result" in init and tools == {"get_balance", "list_recipes", "create_video_job", "get_job"}
          and not call.get("isError"), ", ".join(sorted(tools)))

    # --- Kế hoạch 4: gói Tự có khóa -----------------------------------------------------------------
    c = Shop(base, "c")
    buy(c, "tu_khoa_khoi_dau", args.sepay_key)
    r = c.app("PUT", "/ai-key", json={"provider": "gemini", "key": "AIzaSy-khoa-gia-nghiem-thu-0123456789"})
    check("K4-4a khóa AI giả: gọi thử thật, bị từ chối, không lưu",
          r.status_code == 422 and c.app("GET", "/ai-key").json()["key"] is None, str(r.status_code))
    setup = c.app("GET", "/setup").json()
    check("K4-2 màn thiết lập có 4 bước với gói Tự có khóa", [s["id"] for s in setup["steps"]]
          == ["shop", "product", "voice", "ai_key"])
    with clip.open("rb") as f:
        r = c.app("POST", "/jobs", data=fields, files=[("clips", (clip.name, f, "video/mp4"))])
    jc = r.json()["job_id"]
    job = wait_job(lambda: c.app("GET", f"/jobs/{jc}").json(), args.job_timeout)
    script = (job.get("data") or {}).get("script") or {}
    notes = json.dumps(job.get("stations", {}).get("script", {}), ensure_ascii=False)
    check("K4-4b job gói Tự có khóa, shop chưa có khóa: kịch bản mẫu, báo shop, không dùng khóa Xưởng",
          job.get("status") == "done" and script.get("source") == "mau" and "Khóa AI của shop" in notes,
          f"trạng thái {job.get('status')}, nguồn kịch bản {script.get('source')}")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\nTổng: {len(results) - len(failed)}/{len(results)} tiêu chí đạt")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
