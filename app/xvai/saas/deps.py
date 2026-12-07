"""Dependency FastAPI dùng chung của phần SaaS."""

from __future__ import annotations

import os
from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.xvai.saas import auth
from app.xvai.saas.db import DatabaseNotConfigured, database_url, session_scope
from app.xvai.saas.models import User


def get_db() -> Iterator[Session]:
    try:
        database_url()
    except DatabaseNotConfigured:
        raise HTTPException(503, "Máy chủ chưa cấu hình cơ sở dữ liệu") from None
    with session_scope() as session:
        yield session


def is_dev() -> bool:
    return os.environ.get("XVAI_DEV", "") == "1"


def session_token(request: Request) -> str | None:
    return request.cookies.get(auth.settings()["cookie_name"])


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = auth.user_for_token(db, session_token(request))
    if user is None:
        raise HTTPException(401, "Bạn cần đăng nhập")
    if user.locked_at is not None:
        raise HTTPException(423, "Tài khoản đang bị khóa, hãy liên hệ quản trị viên")
    return user
