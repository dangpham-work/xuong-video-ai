"""Chạy API cho test giao diện (Playwright) của web app. Không dùng cho máy thật.

- Database: tạo lại `<tên>_e2e` trên máy chủ Postgres trong `XVAI_TEST_DATABASE_URL`, rồi migrate.
- Job ghi vào thư mục tạm, không đụng `storage/xvai_jobs/`.
- Webhook Sepay dùng khóa thử `e2e-sepay-key`; tài khoản ngân hàng là số giả.
Cách chạy: `uv run python scripts/xvai/e2e_api.py --port 8090` (Playwright tự gọi).
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _fresh_database(base_url: str) -> str:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = make_url(base_url)
    name = f"{url.database}_e2e"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    return url.set(database=name).render_as_string(hide_password=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--web-origin", default="http://127.0.0.1:3100")
    args = parser.parse_args()
    base = os.environ.get("XVAI_TEST_DATABASE_URL")
    if not base:
        print("Thiếu XVAI_TEST_DATABASE_URL (Postgres để chạy test)", file=sys.stderr)
        return 2
    db_url = _fresh_database(base)
    os.environ.update({
        # Lớp chặn Origin của repo gốc (asgi.py) chỉ nhận cùng origin hoặc origin khai báo ở đây.
        "CORS_ALLOWED_ORIGINS": args.web_origin,
        "XVAI_DATABASE_URL": db_url, "XVAI_DEV": "1", "XVAI_SEPAY_API_KEY": "e2e-sepay-key",
        "XVAI_BANK_BIN": "970436", "XVAI_BANK_ACCOUNT": "0000000000", "XVAI_BANK_ACCOUNT_NAME": "XUONG VIDEO AI E2E",
    })
    from alembic import command

    from app.xvai.saas.db import alembic_config

    command.upgrade(alembic_config(db_url), "head")
    from app.xvai import api as xvai_api

    xvai_api.JOBS_ROOT = Path(tempfile.mkdtemp(prefix="xvai-e2e-jobs-"))
    import uvicorn

    from app.asgi import app

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
