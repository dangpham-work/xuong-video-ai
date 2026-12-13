"""Khóa AI của khách (Kế hoạch 4, T4.5; cấu hình `config/xvai/khoa_ai.yaml`).

- Khóa mã hóa bằng Fernet (thư viện `cryptography`), khóa gốc suy ra từ biến môi trường `XVAI_KEYS_SECRET`.
- Web chỉ thấy 4 ký tự cuối. Khóa không bao giờ ghi vào `job.json`, log hay câu báo lỗi: job chỉ mang dấu
  `ctx.data["ai_key"] = "shop"`, worker đọc khóa từ database lúc gọi LLM.
- Chỉ nhận nhà cung cấp trong cấu hình, gọi tới địa chỉ cố định của họ (không cho nhập địa chỉ riêng: chống SSRF).
- Khóa hỏng giữa chừng: trạm dùng kịch bản mẫu và báo shop, không bao giờ dùng khóa của Xưởng.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import uuid
from functools import lru_cache
from pathlib import Path

import yaml
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.xvai.saas.models import AiKey, Job
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "khoa_ai.yaml"
SECRET_ENV = "XVAI_KEYS_SECRET"
SECRET_MIN = 32
JOB_MARK = "shop"  # giá trị của ctx.data["ai_key"] khi job phải dùng khóa của shop
_KEY_CHARS = re.compile(r"^[A-Za-z0-9_\-.]+$")
_KEY_SHAPES = (re.compile(r"sk-[A-Za-z0-9_\-*.]{6,}"), re.compile(r"AIza[0-9A-Za-z_\-]{8,}"))
MASK = "[khóa đã ẩn]"


class KeysUnavailable(RuntimeError):
    """Máy chủ chưa đặt `XVAI_KEYS_SECRET` (hoặc quá ngắn): không lưu, không đọc khóa được."""


class ShopKeyError(RuntimeError):
    """Job của gói Tự có khóa không lấy được khóa của shop. Câu báo đã ẩn khóa."""


class InvalidKey(ValueError):
    def __init__(self, fields: dict[str, str]):
        super().__init__("invalid_key")
        self.fields = fields


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def providers() -> list[dict]:
    return [{"id": p["id"], "label": p["label"], "help": p.get("help", "")} for p in settings()["providers"]]


def _provider(provider_id: str) -> dict | None:
    return next((p for p in settings()["providers"] if p["id"] == provider_id), None)


def _fernet() -> Fernet:
    secret = os.environ.get(SECRET_ENV, "")
    if len(secret) < SECRET_MIN:
        raise KeysUnavailable(f"Máy chủ chưa đặt {SECRET_ENV} (ít nhất {SECRET_MIN} ký tự)")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))


def encrypt(key: str) -> str:
    return _fernet().encrypt(key.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def redact(text: str, key: str | None = None) -> str:
    """Ẩn khóa (và mọi chuỗi trông như khóa Gemini, OpenAI) khỏi câu báo lỗi trước khi lưu hay hiện."""
    out = str(text)
    if key:
        out = out.replace(key, MASK)
    for shape in _KEY_SHAPES:
        out = shape.sub(MASK, out)
    return out


def app_config(provider_id: str, key: str) -> dict:
    """Cấu hình cho `_generate_response` của repo gốc: chỉ nhà cung cấp, khóa và model; không có địa chỉ riêng."""
    p = _provider(provider_id)
    if p is None:
        raise ShopKeyError("Nhà cung cấp AI không được hỗ trợ")
    name = p["llm_provider"]
    return {"llm_provider": name, f"{name}_api_key": key, f"{name}_model_name": p.get("model") or "",
            f"{name}_base_url": ""}


def clean(body: dict) -> tuple[str, str]:
    """Kiểm ô nhập; chỉ đọc `provider` và `key`, bỏ qua mọi ô khác (vd. địa chỉ máy chủ)."""
    conf = settings()
    errors: dict[str, str] = {}
    provider_id = str(body.get("provider") or "").strip()
    if _provider(provider_id) is None:
        errors["provider"] = "Chỉ nhận khóa Google Gemini hoặc OpenAI"
    key = to_nfc(str(body.get("key") or "")).strip()
    if not key:
        errors["key"] = "Hãy dán khóa AI"
    elif not conf["key_min"] <= len(key) <= conf["key_max"] or not _KEY_CHARS.match(key):
        errors["key"] = "Khóa không đúng dạng. Hãy chép nguyên khóa, không có dấu cách"
    if errors:
        raise InvalidKey(errors)
    return provider_id, key


def _try_key(provider_id: str, key: str) -> str | None:
    """Gọi thử một câu ngắn. Trả None nếu khóa dùng được, hoặc câu báo lỗi đã ẩn khóa."""
    from app.services.llm import _generate_response

    conf = settings()
    try:
        reply = _generate_response(conf["check_prompt"], app_config=app_config(provider_id, key),
                                   request_timeout=float(conf["check_timeout_s"]), max_retries=0)
    except Exception as err:  # lỗi mạng, khóa sai, hết hạn mức…
        return redact(str(err), key)[:300] or "Gọi thử không thành công"
    if not isinstance(reply, str) or not reply.strip():
        return "Nhà cung cấp không trả lời"
    if reply.lstrip().startswith("Error:"):  # repo gốc báo lỗi bằng chuỗi "Error: …"
        return redact(reply.strip(), key)[:300]
    return None


def check(provider_id: str, key: str) -> str | None:
    """Gọi thử khóa; câu báo lỗi luôn được ẩn khóa ở đây, dù lỗi đến từ đâu."""
    error = _try_key(provider_id, key)
    return None if error is None else redact(error, key)[:300]


def view(db: Session, workspace_id: uuid.UUID) -> dict | None:
    row = db.get(AiKey, workspace_id)
    if row is None:
        return None
    return {"provider": row.provider, "last4": row.last4, "updated_at": row.updated_at.isoformat()}


def save(db: Session, workspace_id: uuid.UUID, provider_id: str, key: str) -> None:
    token = encrypt(key)
    row = db.get(AiKey, workspace_id)
    if row is None:
        row = AiKey(workspace_id=workspace_id)
        db.add(row)
    row.provider, row.key_enc, row.last4 = provider_id, token, key[-4:]
    db.flush()
    db.refresh(row)


def remove(db: Session, workspace_id: uuid.UUID) -> None:
    row = db.get(AiKey, workspace_id)
    if row is not None:
        db.delete(row)
        db.flush()


def config_for_workspace(db: Session, workspace_id: uuid.UUID) -> dict:
    row = db.get(AiKey, workspace_id)
    if row is None:
        raise ShopKeyError("Khóa AI của shop chưa có hoặc đã bị xóa. Hãy nhập khóa ở Cài đặt shop")
    try:
        key = decrypt(row.key_enc)
    except (InvalidToken, KeysUnavailable):
        raise ShopKeyError("Khóa AI của shop không đọc được. Hãy nhập lại khóa ở Cài đặt shop") from None
    return app_config(row.provider, key)


def config_for_job(job_id: str) -> dict:
    """Worker gọi lúc chạy trạm: tìm shop của job trong database rồi đọc khóa của shop đó."""
    from app.xvai.saas import db as saas_db

    try:
        jid = uuid.UUID(str(job_id))
    except ValueError:
        raise ShopKeyError("Khóa AI của shop: mã job không hợp lệ") from None
    with saas_db.session_scope() as db:
        job = db.get(Job, jid)
        if job is None:
            raise ShopKeyError("Khóa AI của shop: không tìm thấy job")
        return config_for_workspace(db, job.workspace_id)


def plan_uses_own_key(plan_id: str | None) -> bool:
    from app.xvai.saas import plans

    try:
        return bool(plans.get(plan_id).get("own_ai_key"))
    except plans.UnknownPlan:
        return False
