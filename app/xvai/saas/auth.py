"""Mật khẩu, phiên đăng nhập và giới hạn đăng nhập sai (T2.2).

Token phiên là chuỗi ngẫu nhiên 32 byte nằm trong cookie; Postgres chỉ lưu SHA-256
của nó, nên lộ bảng `sessions` không dùng được để đăng nhập.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import yaml
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.xvai.saas.models import EmailToken, User, UserSession

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "bao_mat.yaml"
_hasher = PasswordHasher()  # argon2id, thông số mặc định của argon2-cffi (RFC 9106, bộ ít bộ nhớ)
_DUMMY_HASH = _hasher.hash("xvai-khong-co-tai-khoan-nay")


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """So mật khẩu; không có tài khoản thì vẫn băm một lần để thời gian trả lời như nhau."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(days=int(settings()["session_days"]))
    db.add(UserSession(id=_digest(token), user_id=user.id, expires_at=expires))
    db.flush()
    return token


def user_for_token(db: Session, token: str | None) -> User | None:
    """User của một phiên còn hạn, chưa đăng xuất; không có thì None."""
    if not token:
        return None
    row = db.get(UserSession, _digest(token))
    if row is None or row.revoked_at is not None or row.expires_at <= datetime.now(UTC):
        return None
    return db.scalar(select(User).where(User.id == row.user_id))


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    row = db.get(UserSession, _digest(token))
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.flush()


def revoke_all_sessions(db: Session, user: User) -> None:
    db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
               .values(revoked_at=datetime.now(UTC)))


def new_email_token(db: Session, user: User, purpose: str) -> str | None:
    """Mã dùng một lần cho link trong thư; None nếu tài khoản đã nhận đủ số thư cho phép trong một giờ."""
    conf, now = settings(), datetime.now(UTC)
    db.execute(select(User.id).where(User.id == user.id).with_for_update())  # hai yêu cầu song song không vượt mức
    recent = db.scalar(select(func.count()).select_from(EmailToken).where(
        EmailToken.user_id == user.id, EmailToken.purpose == purpose, EmailToken.created_at > now - timedelta(hours=1)))
    if recent >= int(conf["mail_max_per_hour"]):
        return None
    life = timedelta(hours=conf["verify_link_hours"]) if purpose == "verify" else timedelta(minutes=conf["reset_link_minutes"])
    token = secrets.token_urlsafe(32)
    db.add(EmailToken(id=_digest(token), user_id=user.id, purpose=purpose, expires_at=now + life))
    db.flush()
    return token


def use_email_token(db: Session, token: str, purpose: str) -> User | None:
    """Đổi mã lấy user và hủy mọi mã cùng loại của user đó. Sai, đã dùng, quá hạn thì None."""
    now = datetime.now(UTC)
    row = db.scalar(select(EmailToken).where(EmailToken.id == _digest(token), EmailToken.purpose == purpose)
                    .with_for_update())
    if row is None or row.used_at is not None or row.expires_at <= now:
        return None
    db.execute(update(EmailToken).where(EmailToken.user_id == row.user_id, EmailToken.purpose == purpose,
                                        EmailToken.used_at.is_(None)).values(used_at=now))
    return db.get(User, row.user_id)


class LoginLimiter:
    """Đếm lần đăng nhập sai theo (email, IP) trong một cửa sổ trượt.

    Lưu trong bộ nhớ tiến trình: đủ cho một tiến trình API (GĐ2). Chạy nhiều tiến trình
    API thì cần bản dùng Redis (ghi ở PR T2.2).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fails: dict[str, deque[float]] = defaultdict(deque)

    def _window(self) -> float:
        return float(settings()["login_window_minutes"]) * 60

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._fails[key]
        while q and now - q[0] > self._window():
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= int(settings()["login_max_failures"])

    def fail(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)

    def clear_email(self, email: str) -> None:
        """Bỏ tạm khóa của một email trên mọi IP (sau khi đặt lại mật khẩu)."""
        with self._lock:
            for key in [k for k in self._fails if k.startswith(f"{email}|")]:
                self._fails.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._fails.clear()


login_limiter = LoginLimiter()
