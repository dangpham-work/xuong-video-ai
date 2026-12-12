"""Fixture Postgres cho test SaaS (GĐ2).

Cần Postgres thật vì ràng buộc CHECK, UNIQUE và khóa dòng phải được kiểm thật.
Đặt `XVAI_TEST_DATABASE_URL` (ví dụ `postgresql+psycopg://xvai:xvai@127.0.0.1:5433/xvai`);
thiếu thì bỏ qua, giống test cần Redis của repo gốc. Mỗi lần chạy tạo một database
tạm tên `xvai_test_<ngẫu nhiên>`, chạy `alembic upgrade head`, xong thì xóa.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

BASE_URL = os.environ.get("XVAI_TEST_DATABASE_URL", "")


def pytest_collection_modifyitems(config, items):
    if BASE_URL:
        return
    skip = pytest.mark.skip(reason="chưa đặt XVAI_TEST_DATABASE_URL")
    for item in items:
        if "saas" in str(item.fspath):
            item.add_marker(skip)


@pytest.fixture(scope="session")
def database_url():
    name = f"xvai_test_{uuid.uuid4().hex[:10]}"
    admin = create_engine(BASE_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(BASE_URL).set(database=name).render_as_string(hide_password=False)
    yield url
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture(scope="session")
def migrated_url(database_url):
    from app.xvai.saas.db import alembic_config
    from alembic import command

    command.upgrade(alembic_config(database_url), "head")
    return database_url


@pytest.fixture
def db(migrated_url):
    """Phiên DB của một test; mọi thứ test ghi bị hoàn tác khi test xong."""
    engine = create_engine(migrated_url)
    conn = engine.connect()
    outer = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    outer.rollback()
    conn.close()
    engine.dispose()


@pytest.fixture
def make_user(db):
    from app.xvai.saas.models import User

    def _make(email: str | None = None) -> User:
        user = User(email=email or f"u{uuid.uuid4().hex[:8]}@vidu.vn", password_hash="x")
        db.add(user)
        db.flush()
        return user

    return _make


@pytest.fixture
def make_workspace(db, make_user):
    from app.xvai.saas.models import Membership, Wallet, Workspace

    def _make(owner=None, balance: int = 0) -> Workspace:
        owner = owner or make_user()
        ws = Workspace(name="Shop thử")
        db.add(ws)
        db.flush()
        db.add_all([Membership(user_id=owner.id, workspace_id=ws.id, role="owner"),
                    Wallet(workspace_id=ws.id, balance=balance)])
        db.flush()
        return ws

    return _make


@pytest.fixture
def make_job(db, make_workspace):
    from app.xvai.saas.models import Job, Membership

    def _make(ws=None) -> Job:
        ws = ws or make_workspace()
        owner_id = db.query(Membership.user_id).filter_by(workspace_id=ws.id).scalar()
        job = Job(workspace_id=ws.id, user_id=owner_id, recipe_id="ban_hang_tu_clip")
        db.add(job)
        db.flush()
        return job

    return _make


@pytest.fixture
def app_client(db, monkeypatch):
    """TestClient của router /api/app, dùng chung phiên DB của test (hoàn tác khi xong)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.xvai.saas import auth, deps, routes_auth

    monkeypatch.setenv("XVAI_DEV", "1")  # cookie không Secure để TestClient (http) gửi lại được
    auth.login_limiter.reset()
    app = FastAPI()
    app.include_router(routes_auth.router)
    app.dependency_overrides[deps.get_db] = lambda: db

    def _make() -> TestClient:
        return TestClient(app)

    return _make


@pytest.fixture
def shops(db, monkeypatch, tmp_path):
    """Hai shop A, B đã đăng nhập (mỗi shop một TestClient) trên app có router tài khoản và job."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.xvai import api as xvai_api
    from app.xvai.saas import auth, deps, routes_admin, routes_auth, routes_events, routes_jobs, routes_payments

    monkeypatch.setenv("XVAI_DEV", "1")
    for k, v in {"XVAI_BANK_BIN": "970436", "XVAI_BANK_ACCOUNT": "0011001234567"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    started: list = []
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: started.append(job_dir))
    auth.login_limiter.reset()
    app = FastAPI()
    app.include_router(routes_auth.router)
    app.include_router(routes_jobs.router)
    app.include_router(routes_payments.router)
    app.include_router(routes_events.router)
    app.include_router(routes_admin.router)
    app.dependency_overrides[deps.get_db] = lambda: db

    def login(email):
        c = TestClient(app)
        r = c.post("/api/app/auth/register", json={"email": email, "password": "matkhau-dai-du"})
        assert r.status_code == 201, r.text
        c.wid = r.json()["workspaces"][0]["id"]
        return c

    def funded(email):
        """Shop có gói còn hạn và 1.000 credit, để test cô lập không vướng 402 (test credit tự nạp riêng)."""
        from datetime import UTC, datetime, timedelta

        from app.xvai.saas import credit
        from app.xvai.saas.models import Workspace

        c = login(email)
        ws = db.get(Workspace, uuid.UUID(c.wid))
        ws.plan_id, ws.plan_expires_at = "tron_goi_khoi_dau", datetime.now(UTC) + timedelta(days=30)
        credit.topup(db, uuid.UUID(c.wid), 1000, payment_id=None)
        return c

    class Shops:
        a = funded("a@vidu.vn")
        b = funded("b@vidu.vn")
        jobs_root = tmp_path / "jobs"
        router = routes_jobs.router

    Shops.app = app
    Shops.started = started
    Shops.new_client = lambda: TestClient(app)

    def make_admin(email="admin@vidu.vn"):
        from app.xvai.saas.models import User

        c = login(email)
        db.query(User).filter(User.email == email).one().role = "admin"
        db.flush()
        return c

    Shops.make_admin = make_admin
    return Shops


@pytest.fixture
def api(shops, db):
    """API đối tác (T5.2): shop A, B có gói Bán chạy và mỗi shop một khóa; `api.key_a`, `api.key_b` là TestClient đã gắn khóa."""
    from fastapi.testclient import TestClient
    from sqlalchemy import select

    from app.xvai.saas import api_keys, routes_api_keys, routes_open_api
    from app.xvai.saas.models import Membership, Workspace

    shops.app.include_router(routes_open_api.router)
    shops.app.include_router(routes_api_keys.router)
    for c in (shops.a, shops.b):
        ws = db.get(Workspace, uuid.UUID(c.wid))
        ws.plan_id = "tron_goi_ban_chay"
        owner = db.scalar(select(Membership.user_id).where(Membership.workspace_id == ws.id))
        _, secret = api_keys.create(db, ws, owner, "Máy chủ")
        client = TestClient(shops.app)
        client.headers["Authorization"] = f"Bearer {secret}"
        client.wid, client.secret = c.wid, secret
        setattr(shops, "key_a" if c is shops.a else "key_b", client)
    db.flush()
    return shops
