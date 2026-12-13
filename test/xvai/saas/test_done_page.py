"""T6.5: trang video đã xong (Figma khung 08): tải cả bộ, hạn lưu, tạo bản mới từ video này."""

import io
import json
import shutil
import zipfile
from datetime import datetime, timedelta

from app.xvai.pipeline.context import JobContext

INPUTS = {"product_name": "Áo thun cotton", "highlights": "mát\nrộng", "price": "199k", "variants": 2}


def new_job(shops, c=None, inputs=INPUTS, files=True, extra=None):
    c = c or shops.a
    data = {"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs, ensure_ascii=False), **(extra or {})}
    r = c.post(f"/api/app/w/{c.wid}/jobs", data=data,
               files=[("clips", ("clip.mp4", b"\x00\x01" * 10, "video/mp4")),
                      ("clips", ("anh.jpg", b"\xff\xd8\xff" * 4, "image/jpeg"))] if files else None)
    return r


def finished(shops, db):
    r = new_job(shops)
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    job_dir = shops.jobs_root / shops.a.wid / jid
    out = job_dir / "output"
    out.mkdir(exist_ok=True)
    for name in ("v1.mp4", "v2.mp4", "v1.jpg", "v2.jpg", "subtitles_v1.ass", "caption.txt", "bao_cao.md",
                 "timeline_v1.json"):
        (out / name).write_bytes(name.encode())
    return jid, job_dir


def test_archive_zips_outputs_without_internal_files(shops, db):
    jid, _ = finished(shops, db)
    r = shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{jid}/archive")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    assert "ao-thun-cotton" in r.headers["content-disposition"]
    names = set(zipfile.ZipFile(io.BytesIO(r.content)).namelist())
    assert names == {"v1.mp4", "v2.mp4", "v1.jpg", "v2.jpg", "subtitles_v1.ass", "caption.txt", "bao_cao.md"}


def test_archive_other_shop_404(shops, db):
    jid, _ = finished(shops, db)
    assert shops.b.get(f"/api/app/w/{shops.b.wid}/jobs/{jid}/archive").status_code == 404


def test_archive_without_output_404(shops, db):
    jid, job_dir = finished(shops, db)
    shutil.rmtree(job_dir / "output")
    assert shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{jid}/archive").status_code == 404


def test_job_detail_has_expiry(shops, db):
    jid, _ = finished(shops, db)
    body = shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{jid}").json()
    created = datetime.fromisoformat(body["created_at"])
    assert datetime.fromisoformat(body["expires_at"]) - created == timedelta(days=7)


def test_new_job_reuses_source_uploads(shops, db):
    jid, job_dir = finished(shops, db)
    r = new_job(shops, files=False, extra={"source_job": jid})
    assert r.status_code == 200, r.text
    new_dir = shops.jobs_root / shops.a.wid / r.json()["job_id"]
    ctx = JobContext.load(new_dir)
    assert len(ctx.inputs["clips"]) == 2
    copied = sorted(p.read_bytes() for p in (new_dir / "uploads").iterdir())
    original = sorted(p.read_bytes() for p in (job_dir / "uploads").iterdir())
    assert copied == original


def test_uploaded_files_win_over_source(shops, db):
    jid, _ = finished(shops, db)
    r = shops.a.post(f"/api/app/w/{shops.a.wid}/jobs",
                     data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(INPUTS, ensure_ascii=False),
                           "source_job": jid},
                     files=[("clips", ("moi.mp4", b"\x09" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    ctx = JobContext.load(shops.jobs_root / shops.a.wid / r.json()["job_id"])
    assert len(ctx.inputs["clips"]) == 1


def test_source_from_other_shop_rejected(shops, db):
    jid, _ = finished(shops, db)
    r = new_job(shops, c=shops.b, files=False, extra={"source_job": jid})
    assert r.status_code == 422
    assert "source_job" in r.json()["errors"]


def test_source_uploads_cleaned_reports_clearly(shops, db):
    jid, job_dir = finished(shops, db)
    shutil.rmtree(job_dir / "uploads")
    r = new_job(shops, files=False, extra={"source_job": jid})
    assert r.status_code == 422
    assert "tải lại" in r.json()["errors"]["source_job"]
