"""Gửi email qua SMTP (T4.2). Cấu hình bằng biến môi trường, không ghi khóa vào repo:

- `XVAI_SMTP_HOST`, `XVAI_SMTP_PORT` (587 dùng STARTTLS, 465 dùng TLS), `XVAI_SMTP_USER`, `XVAI_SMTP_PASSWORD`
- `XVAI_MAIL_FROM`: người gửi; `XVAI_PUBLIC_URL`: địa chỉ web dùng trong link. Không lấy từ header Host
  của yêu cầu, vì người ngoài sửa được header đó để link đặt lại mật khẩu trỏ về máy của họ.
- `XVAI_MAIL_DIR`: chỉ khi `XVAI_DEV=1`, ghi thư ra file thay vì gửi (test giao diện, chạy thử trên máy).
"""

from __future__ import annotations

import os
import smtplib
import ssl
import uuid
from email.message import EmailMessage
from pathlib import Path

from loguru import logger

TIMEOUT = 20


class MailNotConfigured(RuntimeError):
    pass


def link(path: str, token: str) -> str:
    """Link trong thư. Mã nằm sau dấu # nên không tới log của máy chủ web."""
    base = os.environ.get("XVAI_PUBLIC_URL", "http://127.0.0.1:3000").rstrip("/")
    return f"{base}{path}#ma={token}"


def send(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["To"], msg["Subject"] = to, subject
    msg["From"] = os.environ.get("XVAI_MAIL_FROM", "Xưởng Video AI <no-reply@localhost>")
    msg.set_content(body)
    folder = os.environ.get("XVAI_MAIL_DIR", "")
    if folder and os.environ.get("XVAI_DEV") == "1":
        Path(folder).mkdir(parents=True, exist_ok=True)
        (Path(folder) / f"{uuid.uuid4().hex}.txt").write_text(f"{to}\n{subject}\n\n{body}", "utf-8")
        return
    host = os.environ.get("XVAI_SMTP_HOST", "")
    if not host:
        raise MailNotConfigured("chưa đặt XVAI_SMTP_HOST")
    port = int(os.environ.get("XVAI_SMTP_PORT") or 587)
    user, password = os.environ.get("XVAI_SMTP_USER", ""), os.environ.get("XVAI_SMTP_PASSWORD", "")
    tls = ssl.create_default_context()
    server = (smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=tls) if port == 465
              else smtplib.SMTP(host, port, timeout=TIMEOUT))
    with server as smtp:
        if port != 465:
            smtp.starttls(context=tls)
        if user:
            smtp.login(user, password)
        smtp.send_message(msg)


def send_quietly(to: str, subject: str, body: str) -> None:
    """Gửi ở tác vụ nền: lỗi chỉ ghi loại lỗi, vì nội dung lỗi SMTP thường chứa địa chỉ email của khách."""
    try:
        send(to, subject, body)
    except Exception as err:  # noqa: BLE001 - thư hỏng không được làm hỏng việc đăng ký
        logger.error("không gửi được thư '{}': {}", subject, type(err).__name__)
