"""T3.12: công thức chưa bán thì khách không thấy, không tạo được job."""

import json
import uuid

import pytest


@pytest.fixture
def shop(app_client, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import deps, routes_jobs

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path)
    c = app_client()
    c.app.include_router(routes_jobs.router)
    c.post("/api/app/auth/register", json={"email": "an-ct@vidu.vn", "password": "mat-khau-thu-123"})
    wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
    c.base = "/api/app/w/" + wid
    # Shop có gói còn hạn, để bước kiểm gói (T4.1, trả 402) không che bước kiểm công thức ẩn.
    from datetime import UTC, datetime, timedelta

    from app.xvai.saas.models import Workspace
    from app.xvai.saas.plans import settings

    db = c.app.dependency_overrides[deps.get_db]()
    ws = db.get(Workspace, uuid.UUID(wid))
    ws.plan_id, ws.plan_expires_at = settings()["plans"][0]["id"], datetime.now(UTC) + timedelta(days=30)
    db.flush()
    return c


def _statuses(shop, rid):
    return [shop.get(f"{shop.base}/recipes/{rid}").status_code,
            shop.post(f"{shop.base}/jobs/estimate", json={"recipe_id": rid, "inputs": {}}).status_code,
            shop.post(f"{shop.base}/jobs", data={"recipe_id": rid, "inputs": json.dumps({})}).status_code]


def test_hidden_recipe_is_gone_everywhere(shop, monkeypatch):
    ids = lambda: {r["id"] for r in shop.get(f"{shop.base}/recipes").json()["recipes"]}  # noqa: E731
    monkeypatch.delenv("XVAI_HIDDEN_RECIPES", raising=False)
    assert "avatar_ban_hang" in ids() and 404 not in _statuses(shop, "avatar_ban_hang")
    everything = ids()
    monkeypatch.setenv("XVAI_HIDDEN_RECIPES", " avatar_ban_hang , ")
    assert ids() == everything - {"avatar_ban_hang"}
    assert _statuses(shop, "avatar_ban_hang") == [404, 404, 404]
    assert 404 not in _statuses(shop, "ban_hang_tu_clip")
