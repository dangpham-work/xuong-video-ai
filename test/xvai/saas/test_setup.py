"""T4.6: màn thiết lập 4 bước. Tiến độ suy từ dữ liệu đã lưu, nên thoát giữa chừng thì lần sau vào tiếp đúng bước."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.xvai.saas.models import Workspace


@pytest.fixture
def shop(app_client, db, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import ai_keys, routes_ai_keys, routes_products, routes_shop

    monkeypatch.setenv("XVAI_KEYS_SECRET", "bi-mat-thu-nghiem-dai-hon-32-ky-tu-0123456789")
    monkeypatch.setattr(ai_keys, "_try_key", lambda provider, key: None)
    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    c = app_client()
    for r in (routes_shop.router, routes_products.router, routes_ai_keys.router):
        c.app.include_router(r)
    c.post("/api/app/auth/register", json={"email": "thiet-lap@vidu.vn", "password": "mat-khau-thu-123"})
    c.wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
    c.ws = db.get(Workspace, uuid.UUID(c.wid))
    c.ws.plan_id, c.ws.plan_expires_at = "tron_goi_khoi_dau", datetime.now(UTC) + timedelta(days=30)
    db.flush()
    return c


def _setup(c):
    r = c.get(f"/api/app/w/{c.wid}/setup")
    assert r.status_code == 200, r.text
    return r.json()


def test_new_shop_starts_at_step_shop_with_three_steps(shop):
    body = _setup(shop)
    assert [s["id"] for s in body["steps"]] == ["shop", "product", "voice"]
    assert body["next"] == "shop" and body["done"] is False


def test_own_key_plan_adds_ai_key_step(shop, db):
    shop.ws.plan_id = "tu_khoa_khoi_dau"
    db.flush()
    assert [s["id"] for s in _setup(shop)["steps"]] == ["shop", "product", "voice", "ai_key"]


def test_progress_follows_saved_data(shop, db):
    shop.put(f"/api/app/w/{shop.wid}/shop", json={"name": "Mộc An", "industry": "Thời trang"})
    assert _setup(shop)["next"] == "product"
    r = shop.post(f"/api/app/w/{shop.wid}/products", json={"name": "Áo thun", "price": "199k"})
    assert r.status_code == 201, r.text
    assert _setup(shop)["next"] == "voice"
    shop.put(f"/api/app/w/{shop.wid}/shop/default-voice", json={"voice": "vieneu:Trúc Ly"})
    body = _setup(shop)
    assert body["next"] is None and body["done"] is True and all(s["done"] for s in body["steps"])

    shop.ws.plan_id = "tu_khoa_khoi_dau"
    db.flush()
    assert _setup(shop)["next"] == "ai_key"
    shop.put(f"/api/app/w/{shop.wid}/ai-key", json={"provider": "gemini", "key": "AIzaSy-khoa-gia-0123456789abcdef"})
    assert _setup(shop)["done"] is True


def test_profile_without_industry_is_not_done(shop):
    # Chỉ bấm "Dùng giọng này" (tạo hồ sơ rỗng) chưa tính là xong bước thông tin shop.
    shop.put(f"/api/app/w/{shop.wid}/shop/default-voice", json={"voice": "vieneu:Trúc Ly"})
    body = _setup(shop)
    assert body["next"] == "shop" and {s["id"]: s["done"] for s in body["steps"]}["voice"] is True


def test_other_shop_cannot_read_setup(shop, app_client):
    from app.xvai.saas import routes_shop

    other = app_client()
    other.app.include_router(routes_shop.router)
    other.post("/api/app/auth/register", json={"email": "khac@vidu.vn", "password": "mat-khau-thu-123"})
    assert other.get(f"/api/app/w/{shop.wid}/setup").status_code == 404
