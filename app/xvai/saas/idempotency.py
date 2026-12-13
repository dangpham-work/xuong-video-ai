"""Idempotency-Key cho `POST /api/open/v1/jobs` (T5.3).

Đối tác gửi lại một yêu cầu (mạng chập chờn, hết thời gian chờ) với cùng `Idempotency-Key` thì nhận lại
kết quả cũ: chỉ một job, chỉ trừ credit một lần. Khóa riêng cho từng shop, nhớ `idempotency_hours` giờ.
Chỉ nhớ kết quả thành công: yêu cầu lỗi (thiếu credit, quá giới hạn) thì xóa dòng để gửi lại được.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.xvai.saas import api_keys
from app.xvai.saas.models import IdempotencyKey

_KEY = re.compile(r"^[\x21-\x7e]{1,128}$")  # ký tự in được, không dấu cách


class BadKey(Exception):
    pass


class Conflict(Exception):
    """Cùng khóa nhưng nội dung khác."""


class InProgress(Exception):
    """Yêu cầu đầu với khóa này chưa xong."""


@dataclass(frozen=True)
class Replay:
    status_code: int
    body: dict


def check_key(key: str) -> str:
    if not _KEY.match(key):
        raise BadKey
    return key


async def request_hash(form) -> str:
    """Băm nội dung form: ô chữ theo giá trị, file theo tên và nội dung."""
    h = hashlib.sha256()
    for name, value in sorted(form.multi_items(), key=lambda kv: kv[0]):
        h.update(name.encode() + b"\0")
        if isinstance(value, str):
            h.update(b"s" + value.encode() + b"\0")
            continue
        h.update(b"f" + (value.filename or "").encode() + b"\0")
        while chunk := await value.read(1 << 20):
            h.update(chunk)
        await value.seek(0)
        h.update(b"\0")
    return h.hexdigest()


def _insert(db: Session, workspace_id: uuid.UUID, key: str, req_hash: str, now: datetime) -> uuid.UUID | None:
    hours = int(api_keys.settings()["idempotency_hours"])
    stmt = (insert(IdempotencyKey)
            .values(id=uuid.uuid4(), workspace_id=workspace_id, key=key, request_hash=req_hash,
                    expires_at=now + timedelta(hours=hours))
            .on_conflict_do_nothing(constraint="uq_idempotency_workspace_key")
            .returning(IdempotencyKey.id))
    return db.scalar(stmt)


def begin(db: Session, workspace_id: uuid.UUID, key: str, req_hash: str) -> uuid.UUID | Replay:
    """Giữ chỗ cho khóa (trả id dòng) hoặc trả `Replay` nếu khóa đã có kết quả."""
    now = datetime.now(UTC)
    for _ in range(2):
        if rid := _insert(db, workspace_id, key, req_hash, now):
            db.commit()
            return rid
        row = db.scalar(select(IdempotencyKey).where(IdempotencyKey.workspace_id == workspace_id,
                                                     IdempotencyKey.key == key).with_for_update()
                        .execution_options(populate_existing=True))
        if row is None:  # vừa bị xóa (yêu cầu kia lỗi): thử chèn lại
            continue
        if row.expires_at <= now:
            db.delete(row)
            db.flush()
            continue
        if row.request_hash != req_hash:
            db.rollback()
            raise Conflict
        if row.status_code is None:
            db.rollback()
            raise InProgress
        replay = Replay(row.status_code, row.response or {})
        db.rollback()
        return replay
    raise InProgress


def finish(db: Session, rid: uuid.UUID, status_code: int, body: dict) -> None:
    row = db.get(IdempotencyKey, rid)
    if row is not None:
        row.status_code, row.response = status_code, body
        db.commit()


def abandon(db: Session, rid: uuid.UUID) -> None:
    db.rollback()
    db.execute(delete(IdempotencyKey).where(IdempotencyKey.id == rid))
    db.commit()


def purge(db: Session, now: datetime) -> int:
    return db.execute(delete(IdempotencyKey).where(IdempotencyKey.expires_at < now)).rowcount
