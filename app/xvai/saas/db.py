"""Kết nối Postgres và migration.

Chuỗi kết nối đọc từ biến môi trường `XVAI_DATABASE_URL` (không ghi vào config.toml
hay log). Chạy migration: `uv run python -m app.xvai.saas.db upgrade`.
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
ENV_URL = "XVAI_DATABASE_URL"


class DatabaseNotConfigured(RuntimeError):
    """Chưa đặt XVAI_DATABASE_URL."""


def database_url() -> str:
    url = os.environ.get(ENV_URL, "").strip()
    if not url:
        raise DatabaseNotConfigured(f"Chưa đặt biến môi trường {ENV_URL}")
    return url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@contextlib.contextmanager
def session_scope() -> Iterator[Session]:
    """Một giao dịch: commit khi khối chạy xong, rollback khi có lỗi."""
    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def alembic_config(url: str | None = None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    # Alembic dùng ConfigParser: '%' trong mật khẩu phải nhân đôi.
    cfg.set_main_option("sqlalchemy.url", (url or database_url()).replace("%", "%%"))
    return cfg


def main(argv: list[str]) -> int:
    from alembic import command

    action = argv[0] if argv else "upgrade"
    if action == "upgrade":
        command.upgrade(alembic_config(), argv[1] if len(argv) > 1 else "head")
    elif action == "downgrade":
        command.downgrade(alembic_config(), argv[1] if len(argv) > 1 else "-1")
    elif action == "current":
        command.current(alembic_config())
    else:
        print("Dùng: python -m app.xvai.saas.db [upgrade|downgrade|current] [revision]")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
