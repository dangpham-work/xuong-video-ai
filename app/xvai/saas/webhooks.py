"""Webhook gửi đi cho API đối tác (Kế hoạch 5, T5.4).

Job tạo qua API có `webhook_url`: khi job sang `succeeded` hoặc `failed`, xếp một lần gửi vào
`webhook_deliveries`; vòng gửi (`python -m app.xvai.saas.webhooks --every 10`) gửi `POST` có chữ ký
`X-Xvai-Signature: t=<unix>,v1=<hex HMAC-SHA256(khóa, "{t}.{thân}")>`. Không nhận 2xx thì gửi lại theo
`webhook_retry_minutes` rồi ghi `failed`.

Chặn SSRF: chỉ `https`, mọi IP mà tên miền phân giải ra phải là IP công khai; kiểm lúc nhận URL và kiểm
lại lúc gửi, rồi nối thẳng tới đúng IP đã kiểm (không phân giải lần nữa, để chặn đổi DNS giữa chừng).
Không đi theo redirect, chờ tối đa 10 giây.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import socket
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from loguru import logger
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.xvai.saas import api_keys
from app.xvai.saas.models import Job, WebhookDelivery, Workspace

TIMEOUT_SECONDS = 10
FOLLOW_REDIRECTS = False
MAX_URL_LEN = 2000
USER_AGENT = "XuongVideoAI-Webhook/1"
_PUBLIC_STATUS = {"done": "succeeded", "failed": "failed"}


class UnsafeUrl(Exception):
    """URL không được phép (không phải https, trỏ vào mạng nội bộ, không phân giải được)."""


def resolve(host: str) -> list[str]:
    """Mọi IP của `host`. Tách riêng để test thay bằng DNS giả."""
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)})
    except (socket.gaierror, UnicodeError):
        return []


def _public_ip(raw: str) -> bool:
    try:
        ip = ipaddress.ip_address(raw.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def check_url(url: str) -> list[str]:
    """Kiểm `url` rồi trả các IP công khai của nó; không đạt thì báo `UnsafeUrl` kèm lý do tiếng Việt."""
    if len(url) > MAX_URL_LEN:
        raise UnsafeUrl("Địa chỉ quá dài.")
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise UnsafeUrl("Chỉ nhận địa chỉ https://.")
    if parts.username or parts.password:
        raise UnsafeUrl("Địa chỉ không được chứa tên đăng nhập hay mật khẩu.")
    host = parts.hostname
    if not host:
        raise UnsafeUrl("Thiếu tên miền.")
    try:
        parts.port  # noqa: B018  (cổng sai thì báo ValueError)
    except ValueError:
        raise UnsafeUrl("Cổng không hợp lệ.") from None
    ips = [host] if _is_ip(host) else resolve(host)
    if not ips:
        raise UnsafeUrl("Không tìm thấy tên miền này.")
    if not all(_public_ip(ip) for ip in ips):
        raise UnsafeUrl("Địa chỉ trỏ vào mạng nội bộ, không gửi được.")
    return ips


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def sign(secret: str, body: bytes, t: int) -> str:
    mac = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={t},v1={mac}"


def _post(url: str, ip: str, body: bytes, headers: dict) -> int:
    """Gửi `POST` tới đúng `ip` (đã kiểm), giữ tên miền cho SNI và kiểm chứng chỉ. Trả mã HTTP."""
    import certifi
    import urllib3

    parts = urlsplit(url)
    pool = urllib3.HTTPSConnectionPool(
        host=ip, port=parts.port or 443, server_hostname=parts.hostname, assert_hostname=parts.hostname,
        cert_reqs="CERT_REQUIRED", ca_certs=certifi.where(), retries=False,
        timeout=urllib3.Timeout(connect=TIMEOUT_SECONDS, read=TIMEOUT_SECONDS))
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    host_header = parts.hostname + (f":{parts.port}" if parts.port else "")
    try:
        resp = pool.urlopen("POST", path, body=body, headers={**headers, "Host": host_header},
                            redirect=FOLLOW_REDIRECTS, preload_content=False)
        resp.read(64 * 1024, decode_content=False)  # đọc ít thôi: bên nhận không đẩy được dữ liệu lớn vào ta
        resp.release_conn()
        return resp.status
    finally:
        pool.close()


def _file_url(job_id: uuid.UUID, name: str) -> str:
    base = os.environ.get("XVAI_PUBLIC_URL", "").rstrip("/")
    return f"{base}/api/open/v1/jobs/{job_id}/files/{name}"


def enqueue_for(db: Session, job: Job, ctx) -> WebhookDelivery | None:
    """Xếp một lần gửi khi job kết thúc. Mỗi job mỗi sự kiện chỉ một lần, đồng bộ lại không gửi trùng."""
    status = _PUBLIC_STATUS.get(job.status)
    if not job.webhook_url or status is None:
        return None
    event = f"job.{status}"
    if db.scalar(select(exists().where(WebhookDelivery.job_id == job.id, WebhookDelivery.event == event))):
        return None
    files = [{"name": f, "url": _file_url(job.id, f)}
             for f in ((ctx.data.get("export") or {}).get("files") or [])] if status == "succeeded" else []
    now = datetime.now(UTC)
    row = WebhookDelivery(workspace_id=job.workspace_id, job_id=job.id, event=event, url=job.webhook_url,
                          next_attempt_at=now, payload={"event": event, "job_id": str(job.id), "status": status,
                                                        "files": files, "created_at": now.isoformat()})
    db.add(row)
    db.flush()
    return row


def new_delivery(db: Session, workspace_id: uuid.UUID, url: str, event: str, payload: dict,
                 job_id: uuid.UUID | None = None) -> WebhookDelivery:
    row = WebhookDelivery(workspace_id=workspace_id, job_id=job_id, event=event, url=url, payload=payload)
    db.add(row)
    db.flush()
    return row


def send(db: Session, row: WebhookDelivery, now: datetime | None = None, retry: bool = True) -> None:
    """Gửi một lần và ghi kết quả. `retry=False` (gửi thử, gửi lại bằng tay): lỗi thì ghi `failed` luôn."""
    now = now or datetime.now(UTC)
    ws = db.get(Workspace, row.workspace_id)
    body = json.dumps(row.payload, ensure_ascii=False, separators=(",", ":")).encode()
    code: int | None = None
    started = time.monotonic()
    try:
        ip = check_url(row.url)[0]
        t = int(now.timestamp())
        headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT, "X-Xvai-Event": row.event,
                   "X-Xvai-Delivery": str(row.id), "X-Xvai-Signature": sign(api_keys.webhook_secret(ws), body, t)}
        code = _post(row.url, ip, body, headers)
    except UnsafeUrl as err:
        logger.info("bỏ qua lần gửi webhook {}: {}", row.id, err)
    except api_keys.WebhookNotConfigured:
        raise
    except Exception as err:  # hết giờ, từ chối kết nối, chứng chỉ sai: tính là một lần lỗi
        logger.info("gửi webhook {} lỗi: {}", row.id, type(err).__name__)
    row.attempts += 1
    row.response_code = code
    row.duration_ms = int((time.monotonic() - started) * 1000)
    row.updated_at = now
    retries = api_keys.settings()["webhook_retry_minutes"]
    if code is not None and 200 <= code < 300:
        row.status, row.next_attempt_at = "succeeded", None
    elif retry and row.attempts <= len(retries):
        row.status, row.next_attempt_at = "pending", now + timedelta(minutes=int(retries[row.attempts - 1]))
    else:
        row.status, row.next_attempt_at = "failed", None
    db.flush()


def deliver_due(db: Session, now: datetime | None = None, limit: int = 20) -> int:
    """Gửi các lần đã tới giờ. Mỗi dòng được nhận bằng khóa `SKIP LOCKED`, nên chạy nhiều bản cũng không gửi trùng."""
    now = now or datetime.now(UTC)
    rows = db.scalars(select(WebhookDelivery)
                      .where(WebhookDelivery.status == "pending", WebhookDelivery.next_attempt_at <= now)
                      .order_by(WebhookDelivery.next_attempt_at).limit(limit)
                      .with_for_update(skip_locked=True)).all()
    for row in rows:
        send(db, row, now)
    db.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    """`python -m app.xvai.saas.webhooks [--every <giây>]`: gửi các lần đã tới giờ."""
    from app.xvai.saas.db import session_scope

    argv = sys.argv[1:] if argv is None else argv
    every = max(5, int(argv[1])) if argv[:1] == ["--every"] else 0
    while True:
        try:
            with session_scope() as db:
                n = deliver_due(db)
            if n:
                logger.info("đã gửi {} webhook", n)
        except Exception as err:  # Postgres khởi động lại: thử lại lượt sau
            logger.error("vòng gửi webhook lỗi, sẽ thử lại: {}", str(err)[:300])
        if not every:
            return 0
        time.sleep(every)


if __name__ == "__main__":
    sys.exit(main())
