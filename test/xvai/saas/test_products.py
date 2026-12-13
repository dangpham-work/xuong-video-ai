"""T4.4: danh sách sản phẩm. Lưu, cô lập giữa các shop, ảnh giả bị từ chối, chọn sản phẩm lúc tạo job."""

import io
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest
from PIL import Image

from app.xvai.pipeline.context import JobContext
from app.xvai.saas.models import Wallet, Workspace


def _img(w=400, h=300, color=(0, 128, 255), fmt="PNG", mode="RGB") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, (w, h), color).save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def shops(app_client, db, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import routes_jobs, routes_products

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: None)
    out = []
    for name in ("a", "b"):
        c = app_client()
        c.app.include_router(routes_jobs.router)
        c.app.include_router(routes_products.router)
        c.post("/api/app/auth/register", json={"email": f"sp-{name}@vidu.vn", "password": "mat-khau-thu-123"})
        wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
        ws = db.get(Workspace, uuid.UUID(wid))
        ws.plan_id, ws.plan_expires_at = "tron_goi_khoi_dau", datetime.now(UTC) + timedelta(days=30)
        db.get(Wallet, ws.id).balance = 100
        db.flush()
        out.append((c, wid))
    return NS(a=out[0], b=out[1], root=tmp_path / "jobs")


PRODUCT = {"name": "Áo thun cotton Mộc An", "price": "159k, mua 2 tặng 1",
           "highlights": "Vải mát\nKhông xù lông\nĐủ size S–XXL"}


def _create(c, wid, body=PRODUCT):
    r = c.post(f"/api/app/w/{wid}/products", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _add_image(c, wid, pid, data=None, name="a.png"):
    return c.post(f"/api/app/w/{wid}/products/{pid}/images",
                  files={"file": (name, data or _img(), "image/png")})


# ---------- Lưu và đọc ----------

def test_empty_list(shops):
    c, wid = shops.a
    r = c.get(f"/api/app/w/{wid}/products")
    assert r.status_code == 200
    body = r.json()
    assert body["products"] == [] and body["limits"]["max_images"] == 5
    assert body["fill"]["text_fields"]["product_name"] == "name" and "images" in body["fill"]["image_fields"]


def test_create_read_update_product(shops):
    c, wid = shops.a
    p = _create(c, wid)
    assert p["name"] == PRODUCT["name"] and p["images"] == []
    got = c.get(f"/api/app/w/{wid}/products/{p['id']}").json()
    assert got["highlights"] == PRODUCT["highlights"] and got["price"] == PRODUCT["price"]
    r = c.put(f"/api/app/w/{wid}/products/{p['id']}", json=PRODUCT | {"price": "149k"})
    assert r.status_code == 200 and r.json()["price"] == "149k"
    assert [x["id"] for x in c.get(f"/api/app/w/{wid}/products").json()["products"]] == [p["id"]]


def test_text_is_nfc_and_trimmed(shops):
    c, wid = shops.a
    decomposed = "Áo thun"  # "Áo" dạng tổ hợp (NFD)
    p = _create(c, wid, PRODUCT | {"name": f"  {decomposed}  ", "highlights": "  Mát \n\n Rẻ  \n"})
    assert p["name"] == "Áo thun" and p["highlights"] == "Mát\nRẻ"


@pytest.mark.parametrize("patch,field", [({"name": "   "}, "name"),
                                         ({"name": "x" * 121}, "name"),
                                         ({"price": "x" * 81}, "price"),
                                         ({"highlights": "x" * 1001}, "highlights")])
def test_bad_fields_rejected(shops, patch, field):
    c, wid = shops.a
    r = c.post(f"/api/app/w/{wid}/products", json=PRODUCT | patch)
    assert r.status_code == 422
    assert field in r.json()["errors"]


def test_bad_product_id_is_404(shops):
    c, wid = shops.a
    assert c.get(f"/api/app/w/{wid}/products/khong-phai-uuid").status_code == 404
    assert c.get(f"/api/app/w/{wid}/products/{uuid.uuid4()}").status_code == 404


# ---------- Ảnh ----------

def test_images_reencoded_shrunk_and_capped_at_five(shops):
    c, wid = shops.a
    p = _create(c, wid)
    r = _add_image(c, wid, p["id"], _img(4000, 1000, fmt="JPEG"), "to.jpg")
    assert r.status_code == 200, r.text
    name = r.json()["images"][0]
    got = c.get(f"/api/app/w/{wid}/products/{p['id']}/images/{name}")
    assert got.status_code == 200
    assert max(Image.open(io.BytesIO(got.content)).size) == 1920
    for _ in range(4):
        assert _add_image(c, wid, p["id"]).status_code == 200
    r = _add_image(c, wid, p["id"])
    assert r.status_code == 409
    assert len(c.get(f"/api/app/w/{wid}/products/{p['id']}").json()["images"]) == 5


def test_transparent_png_keeps_alpha(shops):
    c, wid = shops.a
    p = _create(c, wid)
    name = _add_image(c, wid, p["id"], _img(mode="RGBA", color=(0, 0, 0, 0))).json()["images"][0]
    img = Image.open(io.BytesIO(c.get(f"/api/app/w/{wid}/products/{p['id']}/images/{name}").content))
    assert img.format == "PNG" and img.mode == "RGBA"


@pytest.mark.parametrize("data", [b"<?php echo 1; ?>", b"\x89PNG\r\n\x1a\n" + b"rac" * 50, b"GIF89a" + b"0" * 100])
def test_fake_image_rejected(shops, data):
    c, wid = shops.a
    p = _create(c, wid)
    assert _add_image(c, wid, p["id"], data).status_code == 422
    assert c.get(f"/api/app/w/{wid}/products/{p['id']}").json()["images"] == []


def test_image_too_big_rejected(shops):
    c, wid = shops.a
    p = _create(c, wid)
    assert _add_image(c, wid, p["id"], b"0" * (8 * 1024 * 1024 + 1)).status_code == 413


def test_delete_one_image(shops):
    c, wid = shops.a
    p = _create(c, wid)
    _add_image(c, wid, p["id"])
    names = _add_image(c, wid, p["id"]).json()["images"]
    assert c.delete(f"/api/app/w/{wid}/products/{p['id']}/images/{names[0]}").status_code == 204
    assert c.get(f"/api/app/w/{wid}/products/{p['id']}").json()["images"] == names[1:]
    assert c.get(f"/api/app/w/{wid}/products/{p['id']}/images/{names[0]}").status_code == 404


@pytest.mark.parametrize("name", ["..%2F..%2Fjob.json", "%2E%2E", "khong-co.png", ".hidden"])
def test_image_name_cannot_escape(shops, name):
    c, wid = shops.a
    p = _create(c, wid)
    assert c.get(f"/api/app/w/{wid}/products/{p['id']}/images/{name}").status_code == 404


# ---------- Cô lập giữa các shop ----------

def test_other_shop_cannot_read_edit_or_delete(shops):
    (ca, wa), (cb, wb) = shops.a, shops.b
    p = _create(ca, wa)
    img = _add_image(ca, wa, p["id"]).json()["images"][0]
    base = f"/api/app/w/{wa}/products/{p['id']}"
    assert cb.get(f"/api/app/w/{wa}/products").status_code == 404
    assert cb.get(base).status_code == 404
    assert cb.put(base, json=PRODUCT).status_code == 404
    assert cb.delete(base).status_code == 404
    assert cb.get(f"{base}/images/{img}").status_code == 404
    assert _add_image(cb, wa, p["id"]).status_code == 404
    # Đi đường workspace của mình mà nhét id sản phẩm của shop A cũng không được
    own = f"/api/app/w/{wb}/products/{p['id']}"
    assert cb.get(own).status_code == 404
    assert cb.put(own, json=PRODUCT).status_code == 404
    assert cb.delete(own).status_code == 404
    assert cb.get(f"{own}/images/{img}").status_code == 404
    assert cb.get(f"/api/app/w/{wb}/products").json()["products"] == []
    assert ca.get(base).json()["name"] == PRODUCT["name"]


# ---------- Dùng sản phẩm khi tạo job ----------

def _job_form(product_id=None, inputs=None, recipe="anh_thanh_video"):
    form = {"recipe_id": recipe, "inputs": json.dumps(inputs or {})}
    if product_id:
        form["product_id"] = product_id
    return form


def test_job_uses_product_images_and_text(shops):
    c, wid = shops.a
    p = _create(c, wid)
    for _ in range(3):
        _add_image(c, wid, p["id"])
    r = c.post(f"/api/app/w/{wid}/jobs", data=_job_form(p["id"]))
    assert r.status_code == 200, r.text
    ctx = JobContext.load(shops.root / wid / r.json()["job_id"])
    assert len(ctx.inputs["images"]) == 3
    assert all((ctx.job_dir / x).is_file() for x in ctx.inputs["images"])
    assert ctx.inputs["product_name"] == PRODUCT["name"] and ctx.inputs["highlights"] == PRODUCT["highlights"]


def test_edited_text_and_uploaded_files_win_over_product(shops):
    c, wid = shops.a
    p = _create(c, wid)
    _add_image(c, wid, p["id"])
    form = _job_form(p["id"], {"product_name": "Tên đã sửa", "highlights": "Ý mới"}, recipe="ban_hang_tu_clip")
    r = c.post(f"/api/app/w/{wid}/jobs", data=form, files=[("clips", ("a.mp4", b"x" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    ctx = JobContext.load(shops.root / wid / r.json()["job_id"])
    assert ctx.inputs["product_name"] == "Tên đã sửa" and ctx.inputs["highlights"] == "Ý mới"
    assert ctx.inputs["price"] == PRODUCT["price"]
    assert len(ctx.inputs["clips"]) == 1 and ctx.inputs["clips"][0].endswith(".mp4")


def test_other_shops_product_cannot_be_used_in_job(shops):
    (ca, wa), (cb, wb) = shops.a, shops.b
    p = _create(ca, wa)
    _add_image(ca, wa, p["id"])
    for pid in (p["id"], "khong-phai-uuid"):
        r = cb.post(f"/api/app/w/{wb}/jobs", data=_job_form(pid))
        assert r.status_code == 422
        assert "product_id" in r.json()["errors"]
    assert cb.get(f"/api/app/w/{wb}/jobs").json()["jobs"] == []
    assert not list((shops.root / wb).glob("*/job.json"))


def test_deleting_product_keeps_existing_job_files(shops):
    c, wid = shops.a
    p = _create(c, wid)
    _add_image(c, wid, p["id"])
    jid = c.post(f"/api/app/w/{wid}/jobs", data=_job_form(p["id"])).json()["job_id"]
    assert c.delete(f"/api/app/w/{wid}/products/{p['id']}").status_code == 204
    assert c.get(f"/api/app/w/{wid}/products/{p['id']}").status_code == 404
    assert not (shops.root / wid / "products" / p["id"]).exists()
    ctx = JobContext.load(shops.root / wid / jid)
    assert all((ctx.job_dir / x).is_file() for x in ctx.inputs["images"])
    assert ctx.inputs["product_name"] == PRODUCT["name"]
    assert c.get(f"/api/app/w/{wid}/jobs/{jid}").status_code == 200


def test_job_without_product_unchanged(shops):
    c, wid = shops.a
    form = _job_form(inputs={"product_name": "Áo", "highlights": "Mát"}, recipe="ban_hang_tu_clip")
    r = c.post(f"/api/app/w/{wid}/jobs", data=form, files=[("clips", ("a.mp4", b"x" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
