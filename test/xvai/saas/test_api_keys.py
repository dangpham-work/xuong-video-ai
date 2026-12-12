"""T5.1: khóa API, khóa bí mật webhook và bảng giá công khai (Kế hoạch 5)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from loguru import logger
from sqlalchemy import select

from app.xvai.saas.models import ApiKey, Membership, User, Workspace

ROOT = "goc-bi-mat-cho-test-webhook-du-32-ky-tu"


@pytest.fixture
def dev(shops, db, monkeypatch):
    """Shop A có gói Bán chạy (được dùng API); shop B giữ gói Khởi đầu."""
    from app.xvai.saas import routes_api_keys

    monkeypatch.setenv("XVAI_WEBHOOK_SECRET", ROOT)
    shops.app.include_router(routes_api_keys.router)
    ws = db.get(Workspace, uuid.UUID(shops.a.wid))
    ws.plan_id = "tron_goi_ban_chay"
    db.flush()
    shops.ws = ws
    return shops


def create(c, name="Máy chủ shop"):
    return c.post(f"/api/app/w/{c.wid}/api-keys", json={"name": name})


def listing(c):
    r = c.get(f"/api/app/w/{c.wid}/api-keys")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def probe(dev, db):
    """Ứng dụng nhỏ có một route cần khóa API, để kiểm `require_api_key` (T5.2 dùng lại)."""
    from app.xvai.saas import api_keys, deps

    app = FastAPI()

    @app.get("/probe")
    def probe_route(scope: api_keys.ApiKeyScope = Depends(api_keys.require_api_key)):
        return {"workspace_id": str(scope.workspace_id)}

    app.dependency_overrides[deps.get_db] = lambda: db
    return TestClient(app)


def test_key_is_shown_once_and_only_its_hash_is_stored(dev, db):
    r = create(dev.a)
    assert r.status_code == 201, r.text
    secret = r.json()["secret"]
    assert secret.startswith("xv_live_") and len(secret) == len("xv_live_") + 32
    row = db.scalar(select(ApiKey).where(ApiKey.workspace_id == dev.ws.id))
    assert secret not in {row.key_hash, row.hint, row.name}
    assert row.hint.startswith("xv_live_") and row.hint.endswith(secret[-4:]) and "…" in row.hint
    keys = listing(dev.a)["keys"]
    assert [k["name"] for k in keys] == ["Máy chủ shop"]
    assert "secret" not in keys[0] and secret not in str(keys)


def test_key_name_is_required_and_normalized(dev):
    assert create(dev.a, "   ").status_code == 422
    assert create(dev.a, "Máy chủ").json()["key"]["name"] == "Máy chủ"


def test_starter_plan_cannot_create_keys(dev):
    data = listing(dev.b)
    assert data["allowed"] is False and "Bán chạy" in data["reason"]
    assert create(dev.b).status_code == 403


def test_expired_plan_cannot_create_keys(dev, db):
    dev.ws.plan_expires_at = datetime.now(UTC) - timedelta(days=1)
    db.flush()
    assert listing(dev.a)["allowed"] is False
    assert create(dev.a).status_code == 403


def test_at_most_five_active_keys(dev):
    ids = [create(dev.a, f"Khóa {i}").json()["key"]["id"] for i in range(5)]
    assert create(dev.a, "Khóa 6").status_code == 409
    assert dev.a.delete(f"/api/app/w/{dev.a.wid}/api-keys/{ids[0]}").status_code == 204
    assert create(dev.a, "Khóa 6").status_code == 201


def test_only_owner_manages_keys(dev, db):
    member = dev.new_client()
    r = member.post("/api/app/auth/register", json={"email": "nv@vidu.vn", "password": "matkhau-dai-du"})
    uid = db.scalar(select(User.id).where(User.email == "nv@vidu.vn"))
    db.add(Membership(user_id=uid, workspace_id=dev.ws.id, role="member"))
    db.flush()
    assert r.status_code == 201
    member.wid = dev.a.wid
    assert listing(member)["role"] == "member"
    assert create(member).status_code == 403
    kid = create(dev.a).json()["key"]["id"]
    assert member.delete(f"/api/app/w/{dev.a.wid}/api-keys/{kid}").status_code == 403


def test_other_shop_cannot_see_or_revoke_keys(dev):
    kid = create(dev.a).json()["key"]["id"]
    assert dev.b.get(f"/api/app/w/{dev.a.wid}/api-keys").status_code == 404
    assert dev.b.delete(f"/api/app/w/{dev.b.wid}/api-keys/{kid}").status_code == 404
    assert dev.b.delete(f"/api/app/w/{dev.b.wid}/api-keys/khong-phai-uuid").status_code == 404
    assert len(listing(dev.a)["keys"]) == 1


def test_api_key_authenticates_both_headers_and_revoke_blocks_it(dev, probe, db):
    created = create(dev.a).json()
    secret, kid = created["secret"], created["key"]["id"]
    assert probe.get("/probe", headers={"Authorization": f"Bearer {secret}"}).json() == {"workspace_id": dev.a.wid}
    assert probe.get("/probe", headers={"X-API-Key": secret}).status_code == 200
    assert db.get(ApiKey, uuid.UUID(kid)).last_used_at is not None
    assert dev.a.delete(f"/api/app/w/{dev.a.wid}/api-keys/{kid}").status_code == 204
    r = probe.get("/probe", headers={"Authorization": f"Bearer {secret}"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "invalid_api_key"
    revoked = [k for k in listing(dev.a)["keys"] if k["id"] == kid][0]
    assert revoked["revoked_at"] is not None


def test_missing_or_wrong_key_is_401(probe):
    r = probe.get("/probe")
    assert r.status_code == 401 and r.json()["detail"]["code"] == "missing_api_key"
    r = probe.get("/probe", headers={"Authorization": "Bearer xv_live_" + "x" * 32})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "invalid_api_key"


def test_key_stops_working_when_plan_expires_or_downgrades(dev, probe, db):
    secret = create(dev.a).json()["secret"]
    h = {"Authorization": f"Bearer {secret}"}
    dev.ws.plan_expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.flush()
    r = probe.get("/probe", headers=h)
    assert r.status_code == 402 and r.json()["detail"]["code"] == "plan_expired"
    dev.ws.plan_expires_at, dev.ws.plan_id = datetime.now(UTC) + timedelta(days=5), "tron_goi_khoi_dau"
    db.flush()
    r = probe.get("/probe", headers=h)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "plan_not_allowed"


def test_key_never_appears_in_logs(dev, probe):
    lines: list[str] = []
    sink = logger.add(lines.append, level="DEBUG")
    try:
        secret = create(dev.a).json()["secret"]
        probe.get("/probe", headers={"Authorization": f"Bearer {secret}"})
        probe.get("/probe", headers={"Authorization": f"Bearer {secret}x"})
    finally:
        logger.remove(sink)
    assert not any(secret in line for line in lines)


def test_webhook_secret_reveal_and_rotate(dev):
    base = f"/api/app/w/{dev.a.wid}/webhook"
    info = dev.a.get(base).json()
    assert info["secret_hint"].startswith("whsec_") and "•" in info["secret_hint"] and info["deliveries"] == []
    first = dev.a.post(f"{base}/reveal").json()["secret"]
    assert first.startswith("whsec_") and first.endswith(info["secret_hint"][-4:])
    assert dev.a.post(f"{base}/reveal").json()["secret"] == first
    rotated = dev.a.post(f"{base}/rotate").json()
    assert rotated["secret"] != first and rotated["rotated_at"]
    other = dev.b.post(f"/api/app/w/{dev.b.wid}/webhook/reveal").json()["secret"]
    assert other not in {first, rotated["secret"]}
    assert dev.b.post(f"{base}/reveal").status_code == 404


def test_webhook_secret_needs_server_root(dev, monkeypatch):
    monkeypatch.setenv("XVAI_WEBHOOK_SECRET", "ngan-qua")
    assert dev.a.post(f"/api/app/w/{dev.a.wid}/webhook/reveal").status_code == 503


def test_recipe_prices_are_public_and_skip_hidden(dev, monkeypatch):
    monkeypatch.setenv("XVAI_HIDDEN_RECIPES", "avatar_ban_hang")
    data = dev.new_client().get("/api/app/recipe-prices").json()
    rows = {r["id"]: r for r in data["recipes"]}
    assert "avatar_ban_hang" not in rows
    assert rows["ban_hang_tu_clip"] | {"title": None} == {
        "id": "ban_hang_tu_clip", "title": None, "base": 5, "per_extra_30s": 3, "example_3x30s": 15}
    assert data["vnd_per_credit"] == 1000
