"""Bảng Postgres của Kế hoạch 2, mục 3.1. Tiền và credit là số nguyên."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

LEDGER_KINDS = ("topup", "hold", "capture", "release", "grant")
JOB_LEDGER_KINDS = ("hold", "capture", "release")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ("user", "admin")), name="ck_users_role"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="user", server_default="user")
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class UserSession(Base):
    """Phiên đăng nhập. `id` là SHA-256 (hex) của token trong cookie, không lưu token gốc."""

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class EmailToken(Base):
    """Mã dùng một lần gửi qua email (T4.2). `id` là SHA-256 của mã, không lưu mã gốc."""

    __tablename__ = "email_tokens"
    __table_args__ = (CheckConstraint(_in("purpose", ("verify", "reset")), name="ck_email_tokens_purpose"),
                      Index("ix_email_tokens_user", "user_id", "purpose", "created_at"))

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class TrialClaim(Base):
    """Hộp thư đã dùng thử. Chỉ lưu bản băm, giữ lại cả khi tài khoản bị xóa."""

    __tablename__ = "trial_claims"

    mailbox: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = _now()


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (CheckConstraint(_in("plan", ("le", "thang")), name="ck_workspaces_plan"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    plan: Mapped[str] = mapped_column(String(16), nullable=False, default="le", server_default="le")
    plan_id: Mapped[str | None] = mapped_column(String(32))  # gói trong goi.yaml (T4.1)
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (CheckConstraint(_in("role", ("owner", "member")), name="ck_memberships_role"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="member", server_default="member")


class Wallet(Base):
    __tablename__ = "wallets"
    __table_args__ = (CheckConstraint("balance >= 0", name="ck_wallets_balance_non_negative"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    balance: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(_in("status", ("queued", "running", "done", "failed")), name="ck_jobs_status"),
        CheckConstraint(f"failure_kind IS NULL OR {_in('failure_kind', ('system', 'user'))}",
                        name="ck_jobs_failure_kind"),
        Index("ix_jobs_workspace_created", "workspace_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    recipe_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", server_default="queued")
    credits_held: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    failure_kind: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = _now()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Voice(Base):
    """Giọng riêng của workspace (T3.10). File mẫu: `<workspace>/voices/<id>.wav`.

    `consent_heard` là lời máy chép được từ đoạn mẫu, giữ làm bằng chứng đồng ý."""

    __tablename__ = "voices"

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    consent_heard: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _now()


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(_in("status", ("pending", "paid", "expired", "review")), name="ck_payments_status"),
        CheckConstraint("amount_vnd > 0 AND credits >= 0", name="ck_payments_positive"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("workspaces.id", ondelete="SET NULL"))
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    amount_vnd: Mapped[int] = mapped_column(BigInteger, nullable=False)
    credits: Mapped[int] = mapped_column(BigInteger, nullable=False)
    plan_id: Mapped[str | None] = mapped_column(String(32))  # có: đơn mua gói; trống: nạp lẻ
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    provider_tx_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    raw: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _now()
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CreditLedger(Base):
    """Sổ credit: số dư ví luôn bằng tổng `delta` của workspace."""

    __tablename__ = "credit_ledger"
    __table_args__ = (
        CheckConstraint(_in("kind", LEDGER_KINDS), name="ck_credit_ledger_kind"),
        # Mỗi job chỉ có một dòng hold, một capture, một release: chạy lại không ghi hai lần.
        Index("uq_credit_ledger_job_kind", "job_id", "kind", unique=True,
              postgresql_where=text(f"job_id IS NOT NULL AND {_in('kind', JOB_LEDGER_KINDS)}")),
        Index("ix_credit_ledger_workspace", "workspace_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    delta: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    payment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
