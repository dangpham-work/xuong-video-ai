"""Sản xuất hàng loạt (T6.7, Figma khung 10) và nhập sản phẩm từ CSV/XLSX. Không biết HTTP."""

from __future__ import annotations

import csv
import io
import json
import re
import uuid
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree

import yaml
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.xvai.saas import credit, job_service, products
from app.xvai.saas.models import Product

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "hang_loat.yaml"
COMMON_KEYS = ("template_style", "voice", "variants", "duration", "voice_speed", "cut_silence", "ai_label",
               "compliance_mode")
ROW_KEYS = ("template_style", "voice")


class BatchError(ValueError):
    pass


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def _inputs(common: dict, item: dict) -> dict:
    out = {k: common[k] for k in COMMON_KEYS if k in common and common[k] not in (None, "")}
    out.update({k: item[k] for k in ROW_KEYS if item.get(k)})
    out["review_script"] = False  # hàng loạt chạy thẳng, không dừng chờ duyệt từng sản phẩm
    return out


def check_items(items) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise BatchError("Chọn ít nhất một sản phẩm")
    if len(items) > int(settings()["max_items"]):
        raise BatchError(f"Mỗi lần chạy tối đa {settings()['max_items']} sản phẩm")
    return [i for i in items if isinstance(i, dict)]


def estimate(common: dict, items: list[dict]) -> int:
    recipe_id = settings()["recipe"]
    return sum(credit.estimate(recipe_id, _inputs(common, i)) for i in items)


async def run(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, common: dict, items: list[dict],
              jobs_root: Path, voices_dir: Path) -> list[dict]:
    """Tạo một job cho mỗi sản phẩm. Hết credit thì dừng, các dòng sau báo lý do."""
    results: list[dict] = []
    out_of_credit = False
    for item in items:
        pid = str(item.get("product_id") or "")
        row = {"product_id": pid, "job_id": None, "error": None}
        results.append(row)
        if out_of_credit:
            row["error"] = "Chưa chạy vì không đủ credit"
            continue
        try:
            product = products.get(db, workspace_id, pid)
        except products.ProductNotFound:
            row["error"] = products.NOT_FOUND
            continue
        if not product.images:
            row["error"] = "Sản phẩm chưa có ảnh hoặc clip. Thêm ảnh ở trang Sản phẩm."
            continue
        form = FormData([("recipe_id", settings()["recipe"]), ("product_id", pid),
                         ("inputs", json.dumps(_inputs(common, item), ensure_ascii=False))])
        try:
            job_id = await job_service.create(db, workspace_id, user_id, form, jobs_root, voices_dir)
        except credit.InsufficientCredit as err:
            out_of_credit = True
            row["error"] = f"Không đủ credit (cần {err.needed}, còn {err.balance})"
        except job_service.InvalidInput as err:
            row["error"] = next(iter(err.fields.values()), "Thông tin chưa hợp lệ")
        else:
            row["job_id"] = str(job_id)
    return results


# --- Nhập sản phẩm ---

def _rows_from_csv(data: bytes) -> list[list[str]]:
    text = data.decode("utf-8-sig", errors="replace")
    return [r for r in csv.reader(io.StringIO(text))]


_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _xml(raw: bytes):
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise BatchError("File Excel không hợp lệ")
    try:
        return ElementTree.fromstring(raw)
    except ElementTree.ParseError:
        raise BatchError("File Excel không hợp lệ") from None


def _col(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref or "A").group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _rows_from_xlsx(data: bytes) -> list[list[str]]:
    limit = float(settings()["import_max_unzipped_mb"]) * 1024 * 1024
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise BatchError("File Excel không hợp lệ") from None
    with z:
        if sum(i.file_size for i in z.infolist()) > limit:
            raise BatchError("File Excel quá lớn")
        names = set(z.namelist())
        sheet = "xl/worksheets/sheet1.xml"
        if sheet not in names:
            raise BatchError("File Excel không có trang tính đầu tiên")
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            for si in _xml(z.read("xl/sharedStrings.xml")).iter(f"{_NS}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{_NS}t")))
        rows = []
        for row in _xml(z.read(sheet)).iter(f"{_NS}row"):
            cells: dict[int, str] = {}
            for c in row.iter(f"{_NS}c"):
                v = c.find(f"{_NS}v")
                kind = c.get("t")
                if kind == "s" and v is not None:
                    value = shared[int(v.text)] if v.text and v.text.isdigit() and int(v.text) < len(shared) else ""
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(f"{_NS}t"))
                else:
                    value = v.text if v is not None and v.text else ""
                cells[_col(c.get("r", ""))] = value
            rows.append([cells.get(i, "") for i in range(max(cells, default=-1) + 1)])
        return rows


def parse_rows(filename: str, data: bytes) -> list[list[str]]:
    if len(data) > float(settings()["import_max_mb"]) * 1024 * 1024:
        raise BatchError(f"File lớn quá {settings()['import_max_mb']} MB")
    if data[:2] == b"PK" or filename.lower().endswith(".xlsx"):
        return _rows_from_xlsx(data)
    return _rows_from_csv(data)


def import_products(db: Session, workspace_id: uuid.UUID, rows: list[list[str]], existing: int) -> dict:
    conf = settings()
    if not rows:
        raise BatchError("File trống")
    header = [h.strip().lower() for h in rows[0]]
    index = {key: header.index(title.lower()) for key, title in conf["columns"].items() if title.lower() in header}
    if "name" not in index:
        raise BatchError(f"Không thấy cột \"{conf['columns']['name']}\" ở hàng đầu")
    body_rows = rows[1:int(conf["import_max_rows"]) + 1]
    room = int(products.settings()["max_products"]) - existing
    created, errors = 0, []
    for n, row in enumerate(body_rows, start=2):
        if not any(cell.strip() for cell in row):
            continue
        get = lambda key: row[index[key]] if key in index and index[key] < len(row) else ""  # noqa: E731
        highlights = get("highlights").replace(conf["highlight_separator"], "\n")
        clean, errs = products.clean_fields({"name": get("name"), "price": get("price"), "highlights": highlights})
        if errs:
            errors.append({"row": n, "message": next(iter(errs.values()))})
            continue
        if created >= room:
            errors.append({"row": n, "message": f"Shop đã đủ {products.settings()['max_products']} sản phẩm"})
            continue
        db.add(Product(workspace_id=workspace_id, images=[], **clean))
        created += 1
    db.flush()
    return {"created": created, "errors": errors}


def template_csv() -> str:
    cols = settings()["columns"]
    sep = settings()["highlight_separator"]
    return ("﻿" + ",".join([cols["name"], cols["price"], cols["highlights"]]) + "\n"
            + f"Áo thun cotton nam,199k,Vải mát {sep} Không bai cổ {sep} Đủ size\n")
