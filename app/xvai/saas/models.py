"""Bảng Postgres của Kế hoạch 2, mục 3.1. Tiền và credit là số nguyên."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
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
    # Khóa bí mật webhook suy ra từ XVAI_WEBHOOK_SECRET và số phiên bản này; đổi khóa thì tăng số (T5.1).
    webhook_secret_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    webhook_rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class ShopProfile(Base):
    """Hồ sơ shop (T4.3). Tên shop là `workspaces.name`; logo là file `shop/logo.png` của workspace."""

    __tablename__ = "shop_profiles"
    __table_args__ = (CheckConstraint("accent_color IS NULL OR accent_color ~ '^#[0-9A-F]{6}$'",
                                      name="ck_shop_profiles_color"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    industry: Mapped[str | None] = mapped_column(String(60))
    accent_color: Mapped[str | None] = mapped_column(String(7))
    cta: Mapped[str | None] = mapped_column(String(80))
    default_voice: Mapped[str | None] = mapped_column(String(120))
    default_template: Mapped[str | None] = mapped_column(String(64))
    subtitle_font: Mapped[str | None] = mapped_column(String(64))  # T6.9: chỉ phông OFL trong ho_so_shop.yaml
    compliance_mode: Mapped[str | None] = mapped_column(String(16))
    has_logo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now(), nullable=False)


class AiKey(Base):
    """Khóa AI của khách (T4.5), một khóa cho một shop. `key_enc` mã hóa Fernet; web chỉ thấy `last4`."""

    __tablename__ = "ai_keys"
    __table_args__ = (CheckConstraint("provider IN ('gemini', 'openai')", name="ck_ai_keys_provider"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    key_enc: Mapped[str] = mapped_column(Text, nullable=False)
    last4: Mapped[str] = mapped_column(String(4), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now(), nullable=False)


class Product(Base):
    """Sản phẩm của shop (T4.4). Ảnh là file trong `products/<id>/` của workspace, `images` giữ tên theo thứ tự."""

    __tablename__ = "products"
    __table_args__ = (CheckConstraint("jsonb_typeof(images) = 'array'", name="ck_products_images"),
                      Index("ix_products_workspace", "workspace_id", "created_at"))

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    price: Mapped[str | None] = mapped_column(String(80))
    highlights: Mapped[str | None] = mapped_column(Text)
    images: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now(), nullable=False)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (CheckConstraint(_in("role", ("owner", "member", "viewer")), name="ck_memberships_role"),)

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
        CheckConstraint(_in("status", ("queued", "running", "review", "done", "failed")), name="ck_jobs_status"),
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
    webhook_url: Mapped[str | None] = mapped_column(Text)  # job tạo qua API đối tác (T5.4)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # khách xóa ở Thư viện (T6.4)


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


class ApiKey(Base):
    """Khóa API của đối tác (T5.1). Chỉ lưu SHA-256 của khóa; `hint` để người dùng nhận ra khóa."""

    __tablename__ = "api_keys"
    __table_args__ = (Index("ix_api_keys_workspace", "workspace_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    hint: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = _now()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApiCallLog(Base):
    """Một lần gọi `/api/open/v1` đã xác thực (T5.2): chỉ dòng tóm tắt, không lưu thân request hay khóa.

    `path` là mẫu đường dẫn (`/jobs/{job_id}`), không phải đường dẫn thật. Giữ `call_log_days` ngày.
    """

    __tablename__ = "api_call_logs"
    __table_args__ = (Index("ix_api_call_logs_workspace", "workspace_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    key_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("api_keys.id", ondelete="SET NULL"))
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    path: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _now()


class IdempotencyKey(Base):
    """Kết quả của `POST /jobs` theo `Idempotency-Key` (T5.3): gửi lại cùng khóa thì trả lại kết quả cũ.

    `status_code` rỗng là yêu cầu đầu đang chạy. Chỉ nhớ kết quả thành công; lỗi thì xóa dòng để gửi lại được.
    """

    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("workspace_id", "key", name="uq_idempotency_workspace_key"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer)
    response: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _now()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WebhookDelivery(Base):
    """Một lần báo job xong hoặc lỗi (hoặc sự kiện thử `ping`) tới `webhook_url` của đối tác (T5.1, T5.4)."""

    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        CheckConstraint(_in("status", ("pending", "succeeded", "failed")), name="ck_webhook_deliveries_status"),
        Index("ix_webhook_deliveries_workspace", "workspace_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    event: Mapped[str] = mapped_column(String(32), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    response_code: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload: Mapped[dict | None] = mapped_column(JSONB)  # thân đã gửi (T5.4); gửi lại dùng đúng thân này
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FormTemplate(Base):
    """Mẫu đã lưu của form tạo video (T6.6): ô nhập không gồm file."""

    __tablename__ = "form_templates"
    __table_args__ = (CheckConstraint("jsonb_typeof(inputs) = 'object'", name="ck_form_templates_inputs"),
                      Index("ix_form_templates_workspace", "workspace_id", "created_at"))

    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    recipe_id: Mapped[str] = mapped_column(String(64), nullable=False)
    inputs: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Invite(Base):
    """Lời mời vào shop (T6.9). Chỉ lưu mã băm; mã gốc nằm trong link gửi qua email."""

    __tablename__ = "invites"
    __table_args__ = (CheckConstraint(_in("role", ("member", "viewer")), name="ck_invites_role"),
                      Index("ix_invites_workspace", "workspace_id"))

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    invited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
