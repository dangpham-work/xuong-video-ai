"""T4.3: hồ sơ shop. Lưu, cô lập giữa các shop, logo giả bị từ chối, hồ sơ chép vào job lúc tạo."""

import io
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest
from PIL import Image

from app.xvai.pipeline.context import JobContext
from app.xvai.saas.models import Wallet, Workspace


def _png(w=300, h=150, color=(255, 0, 0), fmt="PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def shops(app_client, db, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import routes_jobs, routes_shop

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: None)
    out = []
    for name in ("a", "b"):
        c = app_client()
        c.app.include_router(routes_jobs.router)
        c.app.include_router(routes_shop.router)
        c.post("/api/app/auth/register", json={"email": f"shop-{name}@vidu.vn", "password": "mat-khau-thu-123"})
        wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
        ws = db.get(Workspace, uuid.UUID(wid))
        ws.plan_id, ws.plan_expires_at = "tron_goi_khoi_dau", datetime.now(UTC) + timedelta(days=30)
        db.get(Wallet, ws.id).balance = 100
        db.flush()
        out.append((c, wid))
    return NS(a=out[0], b=out[1], root=tmp_path / "jobs")


PROFILE = {"name": "Mộc An Store", "industry": "Thời trang", "accent_color": "#ff5722",
           "cta": "Ghé Mộc An, freeship đơn từ 99k!", "default_voice": "vieneu:Trúc Ly",
           "default_template": "review_chan_that"}


def test_empty_profile_has_defaults(shops):
    c, wid = shops.a
    r = c.get(f"/api/app/w/{wid}/shop")
    assert r.status_code == 200
    body = r.json()
    assert body["has_logo"] is False and body["accent_color"] is None and body["cta"] is None
    assert "Thời trang" in body["options"]["industries"]


def test_save_and_read_back_profile(shops):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/shop", json=PROFILE)
    assert r.status_code == 200, r.text
    body = c.get(f"/api/app/w/{wid}/shop").json()
    assert body["name"] == "Mộc An Store" and body["accent_color"] == "#FF5722"
    assert body["cta"] == PROFILE["cta"] and body["default_template"] == "review_chan_that"
    # tên shop cũng là tên workspace ở thanh menu
    assert c.get("/api/app/workspaces").json()["workspaces"][0]["name"] == "Mộc An Store"


@pytest.mark.parametrize("patch,field", [({"accent_color": "đỏ"}, "accent_color"),
                                         ({"cta": "x" * 81}, "cta"),
                                         ({"name": "   "}, "name"),
                                         ({"industry": "Buôn lậu"}, "industry"),
                                         ({"default_template": "khong_co"}, "default_template")])
def test_bad_fields_rejected(shops, patch, field):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/shop", json=PROFILE | patch)
    assert r.status_code == 422
    assert field in json.dumps(r.json())


def test_other_shop_cannot_read_or_write(shops):
    (ca, wa), (cb, _) = shops.a, shops.b
    ca.put(f"/api/app/w/{wa}/shop", json=PROFILE)
    ca.put(f"/api/app/w/{wa}/shop/logo", files={"file": ("logo.png", _png(), "image/png")})
    assert cb.get(f"/api/app/w/{wa}/shop").status_code == 404
    assert cb.put(f"/api/app/w/{wa}/shop", json=PROFILE).status_code == 404
    assert cb.get(f"/api/app/w/{wa}/shop/logo").status_code == 404
    assert cb.put(f"/api/app/w/{wa}/shop/logo", files={"file": ("l.png", _png(), "image/png")}).status_code == 404
    assert cb.delete(f"/api/app/w/{wa}/shop/logo").status_code == 404


def test_logo_reencoded_to_png_and_shrunk(shops):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/shop/logo", files={"file": ("logo.jpg", _png(1600, 800, fmt="JPEG"), "image/jpeg")})
    assert r.status_code == 200, r.text
    assert c.get(f"/api/app/w/{wid}/shop").json()["has_logo"] is True
    got = c.get(f"/api/app/w/{wid}/shop/logo")
    assert got.status_code == 200 and got.headers["content-type"] == "image/png"
    img = Image.open(io.BytesIO(got.content))
    assert img.format == "PNG" and max(img.size) == 512


@pytest.mark.parametrize("data", [b"<?php echo 1; ?>", b"\x89PNG\r\n\x1a\n" + b"rac" * 50, b"GIF89a" + b"0" * 100])
def test_fake_image_rejected(shops, data):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/shop/logo", files={"file": ("logo.png", data, "image/png")})
    assert r.status_code == 422
    assert c.get(f"/api/app/w/{wid}/shop").json()["has_logo"] is False


def test_logo_too_big_rejected(shops):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/shop/logo", files={"file": ("logo.png", b"0" * (2 * 1024 * 1024 + 1), "image/png")})
    assert r.status_code == 413


def test_delete_logo(shops):
    c, wid = shops.a
    c.put(f"/api/app/w/{wid}/shop/logo", files={"file": ("logo.png", _png(), "image/png")})
    assert c.delete(f"/api/app/w/{wid}/shop/logo").status_code == 204
    assert c.get(f"/api/app/w/{wid}/shop").json()["has_logo"] is False
    assert c.get(f"/api/app/w/{wid}/shop/logo").status_code == 404


def _make_job(c, wid):
    form = {"recipe_id": "ban_hang_tu_clip",
            "inputs": json.dumps({"product_name": "Áo thun", "highlights": "Mát\nRẻ"})}
    r = c.post(f"/api/app/w/{wid}/jobs", data=form, files=[("clips", ("a.mp4", b"x" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    return r.json()["job_id"]


def test_job_without_profile_has_no_shop_data(shops):
    c, wid = shops.a
    jid = _make_job(c, wid)
    ctx = JobContext.load(shops.root / wid / jid)
    assert "shop" not in ctx.data


def test_profile_copied_into_job_and_later_edits_do_not_change_it(shops):
    c, wid = shops.a
    c.put(f"/api/app/w/{wid}/shop", json=PROFILE)
    c.put(f"/api/app/w/{wid}/shop/logo", files={"file": ("logo.png", _png(), "image/png")})
    jid = _make_job(c, wid)
    ctx = JobContext.load(shops.root / wid / jid)
    shop = ctx.data["shop"]
    assert shop["accent_color"] == "#FF5722" and shop["cta"] == PROFILE["cta"]
    assert (ctx.job_dir / shop["logo"]).is_file()
    c.delete(f"/api/app/w/{wid}/shop/logo")
    c.put(f"/api/app/w/{wid}/shop", json=PROFILE | {"cta": "Câu mới"})
    again = JobContext.load(shops.root / wid / jid)
    assert again.data["shop"]["cta"] == PROFILE["cta"] and (again.job_dir / shop["logo"]).is_file()


def test_shop_b_job_never_gets_shop_a_profile(shops):
    (ca, wa), (cb, wb) = shops.a, shops.b
    ca.put(f"/api/app/w/{wa}/shop", json=PROFILE)
    ca.put(f"/api/app/w/{wa}/shop/logo", files={"file": ("logo.png", _png(), "image/png")})
    jid = _make_job(cb, wb)
    assert "shop" not in JobContext.load(shops.root / wb / jid).data
