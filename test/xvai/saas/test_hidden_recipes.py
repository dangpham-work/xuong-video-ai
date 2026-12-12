"""T3.12: công thức chưa bán thì khách không thấy, không tạo được job."""

import json

import pytest


@pytest.fixture
def shop(app_client, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import routes_jobs

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path)
    c = app_client()
    c.app.include_router(routes_jobs.router)
    c.post("/api/app/auth/register", json={"email": "an-ct@vidu.vn", "password": "mat-khau-thu-123"})
    c.base = "/api/app/w/" + c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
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
