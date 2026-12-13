"""T6.7: sản xuất hàng loạt và nhập sản phẩm từ Excel/CSV (Figma khung 10)."""

import io
import uuid
import zipfile

import pytest
from PIL import Image
from sqlalchemy import select

from app.xvai.pipeline.context import JobContext
from app.xvai.saas.models import Job, Product, Wallet


@pytest.fixture
def client(shops):
    from app.xvai.saas import routes_batch, routes_products

    shops.app.include_router(routes_products.router)
    shops.app.include_router(routes_batch.router)
    return shops


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, format="PNG")
    return buf.getvalue()


def product(c, name, image=True, price="199k"):
    r = c.post(f"/api/app/w/{c.wid}/products", json={"name": name, "price": price, "highlights": "mát\nrộng"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    if image:
        r = c.post(f"/api/app/w/{c.wid}/products/{pid}/images", files={"file": ("a.png", png(), "image/png")})
        assert r.status_code in (200, 201), r.text
    return pid


COMMON = {"template_style": "hook_can_canh", "voice": "vieneu:Trúc Ly", "variants": 2, "duration": 30}


def test_batch_creates_one_job_per_product(client, db):
    a = product(client.a, "Áo thun")
    b = product(client.a, "Son lì")
    r = client.a.post(f"/api/app/w/{client.a.wid}/batch", json={
        "common": COMMON, "items": [{"product_id": a}, {"product_id": b, "template_style": "flash_sale",
                                                         "voice": "vieneu:Thùy Dung"}]})
    assert r.status_code == 200, r.text
    rows = r.json()["results"]
    assert [x["product_id"] for x in rows] == [a, b] and all(x["job_id"] for x in rows)
    ctx_b = JobContext.load(client.jobs_root / client.a.wid / rows[1]["job_id"])
    assert ctx_b.inputs["product_name"] == "Son lì" and ctx_b.inputs["price"] == "199k"
    assert ctx_b.inputs["template_style"] == "flash_sale" and ctx_b.inputs["voice"] == "vieneu:Thùy Dung"
    assert ctx_b.inputs["variants"] == 2 and ctx_b.inputs["review_script"] is False
    assert len(ctx_b.inputs["clips"]) == 1
    assert len(client.started) == 2


def test_product_without_images_is_reported(client, db):
    a = product(client.a, "Không ảnh", image=False)
    r = client.a.post(f"/api/app/w/{client.a.wid}/batch", json={"common": COMMON, "items": [{"product_id": a}]})
    assert r.status_code == 200
    assert r.json()["results"][0]["job_id"] is None
    assert "ảnh" in r.json()["results"][0]["error"]


def test_stops_when_credit_runs_out(client, db):
    a, b = product(client.a, "A"), product(client.a, "B")
    db.get(Wallet, uuid.UUID(client.a.wid)).balance = 12  # đủ 1 job 2 bản (10 credit)
    db.flush()
    rows = client.a.post(f"/api/app/w/{client.a.wid}/batch",
                         json={"common": COMMON, "items": [{"product_id": a}, {"product_id": b}]}).json()["results"]
    assert rows[0]["job_id"] and rows[1]["job_id"] is None and "credit" in rows[1]["error"]


def test_estimate(client, db):
    a, b = product(client.a, "A"), product(client.a, "B")
    r = client.a.post(f"/api/app/w/{client.a.wid}/batch/estimate",
                      json={"common": COMMON, "items": [{"product_id": a}, {"product_id": b}]})
    assert r.status_code == 200
    body = r.json()
    assert body["credits"] == 20 and body["videos"] == 4 and body["enough"] is True


def test_other_shop_product_rejected(client, db):
    a = product(client.a, "A")
    rows = client.b.post(f"/api/app/w/{client.b.wid}/batch",
                         json={"common": COMMON, "items": [{"product_id": a}]}).json()["results"]
    assert rows[0]["job_id"] is None
    assert db.scalar(select(Job.id).where(Job.workspace_id == uuid.UUID(client.b.wid))) is None


def test_too_many_items(client, monkeypatch):
    from app.xvai.saas import batch

    monkeypatch.setitem(batch.settings(), "max_items", 1)
    r = client.a.post(f"/api/app/w/{client.a.wid}/batch",
                      json={"common": COMMON, "items": [{"product_id": str(uuid.uuid4())}] * 2})
    assert r.status_code == 422


# --- Nhập sản phẩm ---

CSV = "Tên sản phẩm,Giá,Điểm nổi bật\nÁo thun cotton,199k,Vải mát | Form rộng\n,99k,thiếu tên\nSon lì,129k,\n"


def test_import_csv(client, db):
    r = client.a.post(f"/api/app/w/{client.a.wid}/products/import",
                      files={"file": ("sp.csv", CSV.encode("utf-8-sig"), "text/csv")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] == 2
    assert body["errors"] == [{"row": 3, "message": "Hãy nhập tên sản phẩm"}]
    p = db.scalar(select(Product).where(Product.name == "Áo thun cotton"))
    assert p.highlights == "Vải mát\nForm rộng" and p.price == "199k"


def xlsx(rows) -> bytes:
    """XLSX tối thiểu (chuỗi chung) như Excel lưu."""
    strings = [c for row in rows for c in row]
    sst = "".join(f"<si><t>{s}</t></si>" for s in strings)
    cells, k = [], 0
    for r, row in enumerate(rows, 1):
        cs = []
        for col, _ in enumerate(row):
            cs.append(f'<c r="{"ABC"[col]}{r}" t="s"><v>{k}</v></c>')
            k += 1
        cells.append(f'<row r="{r}">{"".join(cs)}</row>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml",
                   f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{sst}</sst>')
        z.writestr("xl/worksheets/sheet1.xml",
                   '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   f'<sheetData>{"".join(cells)}</sheetData></worksheet>')
    return buf.getvalue()


def test_import_xlsx(client, db):
    data = xlsx([["Tên sản phẩm", "Giá", "Điểm nổi bật"], ["Nồi gốm", "349k", "Không cháy"]])
    r = client.a.post(f"/api/app/w/{client.a.wid}/products/import",
                      files={"file": ("sp.xlsx", data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 1
    assert db.scalar(select(Product.price).where(Product.name == "Nồi gốm")) == "349k"


def test_import_rejects_xml_with_doctype(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", '<!DOCTYPE x [<!ENTITY a "b">]><worksheet/>')
    r = client.a.post(f"/api/app/w/{client.a.wid}/products/import", files={"file": ("x.xlsx", buf.getvalue(), "application/zip")})
    assert r.status_code == 422


def test_import_rejects_zip_bomb(client, monkeypatch):
    from app.xvai.saas import batch

    monkeypatch.setitem(batch.settings(), "import_max_unzipped_mb", 0.001)
    data = xlsx([["Tên sản phẩm"], ["A" * 5000]])
    r = client.a.post(f"/api/app/w/{client.a.wid}/products/import", files={"file": ("x.xlsx", data, "application/zip")})
    assert r.status_code == 422


def test_import_template_csv(client):
    r = client.a.get(f"/api/app/w/{client.a.wid}/products/import-template.csv")
    assert r.status_code == 200 and r.text.lstrip("﻿").startswith("Tên sản phẩm,Giá,Điểm nổi bật")
