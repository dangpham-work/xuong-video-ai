"""Router SaaS của Xưởng đã gắn vào app thật (không cần Postgres)."""

from app.router import root_api_router


def test_auth_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/auth/register", "/api/app/auth/login", "/api/app/auth/logout", "/api/app/auth/me"} <= paths


def test_saas_route_returns_503_without_database(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.xvai.saas import db, routes_auth

    monkeypatch.delenv(db.ENV_URL, raising=False)
    db.get_engine.cache_clear()
    db._session_factory.cache_clear()
    app = FastAPI()
    app.include_router(routes_auth.router)
    r = TestClient(app).post("/api/app/auth/login", json={"email": "a@b.vn", "password": "x"})
    assert r.status_code == 503
    assert r.json()["detail"] == "Máy chủ chưa cấu hình cơ sở dữ liệu"


def test_job_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/workspaces", "/api/app/w/{wid}/jobs", "/api/app/w/{wid}/jobs/{job_id}/files/{name}"} <= paths


def test_payment_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/webhooks/sepay", "/api/app/w/{wid}/topups", "/api/app/topup-packages"} <= paths


def test_event_routes_registered():
    assert "/api/app/w/{wid}/jobs/{job_id}/events" in {r.path for r in root_api_router.routes}


def test_admin_routes_registered():
    assert "/api/app/admin/overview" in {r.path for r in root_api_router.routes}


def test_shop_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/w/{wid}/shop", "/api/app/w/{wid}/shop/logo"} <= paths


def test_product_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/w/{wid}/products", "/api/app/w/{wid}/products/{product_id}",
            "/api/app/w/{wid}/products/{product_id}/images/{name}"} <= paths


def test_ai_key_routes_registered():
    paths = {r.path for r in root_api_router.routes}
    assert {"/api/app/w/{wid}/ai-key", "/api/app/w/{wid}/ai-key/check"} <= paths
