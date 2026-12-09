"""T2.1: cấu hình kết nối Postgres (không cần Postgres thật)."""

import pytest

from app.xvai.saas import db


def test_missing_database_url_raises(monkeypatch):
    monkeypatch.delenv(db.ENV_URL, raising=False)
    with pytest.raises(db.DatabaseNotConfigured):
        db.database_url()


def test_alembic_config_escapes_percent_in_password():
    cfg = db.alembic_config("postgresql+psycopg://u:p%40ss@h:5432/d")
    assert cfg.get_main_option("sqlalchemy.url") == "postgresql+psycopg://u:p%40ss@h:5432/d"
    assert cfg.get_main_option("script_location").endswith("migrations")
