import json

import pytest

from app.xvai.pipeline.context import JobContext, StationState, UnsafePathError


def test_create_writes_job_json_and_dirs(tmp_path):
    ctx = JobContext.create(tmp_path, {"product_name": "Áo thun"})
    assert (ctx.job_dir / "job.json").is_file()
    assert (ctx.job_dir / "workspace_temp").is_dir()
    assert (ctx.job_dir / "output").is_dir()
    loaded = JobContext.load(ctx.job_dir)
    assert loaded.inputs == {"product_name": "Áo thun"}
    assert loaded.job_id == ctx.job_id


def test_create_uses_given_job_id(tmp_path):
    ctx = JobContext.create(tmp_path, {}, job_id="abc")
    assert ctx.job_dir == tmp_path / "abc"


def test_save_roundtrips_station_state(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    ctx.data["ingest"] = {"media": [{"path": "workspace_temp/ingest/a.mp4"}]}
    ctx.stations["ingest"] = StationState(status="done", fallback="ffmpeg", notes=["ghi chú"])
    ctx.save()
    again = JobContext.load(ctx.job_dir)
    assert again.data == ctx.data
    assert again.stations["ingest"].fallback == "ffmpeg"
    assert again.stations["ingest"].notes == ["ghi chú"]


@pytest.mark.parametrize("rel", ["../x.mp4", "/etc/passwd", "a/../../b", "output/../../c"])
def test_resolve_rejects_escape(tmp_path, rel):
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(UnsafePathError):
        ctx.resolve(rel)


def test_resolve_rejects_symlink_outside(tmp_path):
    ctx = JobContext.create(tmp_path / "jobs", {})
    (ctx.job_dir / "link").symlink_to(tmp_path)
    with pytest.raises(UnsafePathError):
        ctx.resolve("link/x")


def test_resolve_and_relpath_roundtrip(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    p = ctx.resolve("output/v1.mp4")
    assert p.parent == (ctx.job_dir / "output").resolve()
    assert ctx.relpath(p) == "output/v1.mp4"


def test_temp_dir_created_per_station(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    d = ctx.temp_dir("ingest")
    assert d.is_dir() and ctx.relpath(d) == "workspace_temp/ingest"


def test_temp_dir_rejects_bad_station_name(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(UnsafePathError):
        ctx.temp_dir("../x")


def test_save_is_atomic_json(tmp_path):
    ctx = JobContext.create(tmp_path, {"t": "Giá 199k"})
    ctx.save()
    raw = (ctx.job_dir / "job.json").read_text("utf-8")
    assert "Giá 199k" in raw  # ensure_ascii=False
    assert json.loads(raw)["inputs"]["t"] == "Giá 199k"
    assert not list(ctx.job_dir.glob("*.tmp"))


def test_save_from_many_threads_does_not_collide(tmp_path):
    # Lỗi I4: file tạm .job.json.<pid>.tmp trùng tên giữa các luồng cùng tiến trình.
    from concurrent.futures import ThreadPoolExecutor
    ctx = JobContext.create(tmp_path, {})

    def work(n):
        for _ in range(40):
            ctx.save()

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, range(8)))
    assert JobContext.load(ctx.job_dir).job_id == ctx.job_id
    assert not list(ctx.job_dir.glob(".job.json*"))


def test_saved_job_file_has_normal_permissions(tmp_path, monkeypatch):
    # mkstemp tạo file 0600; job.json phải theo umask như file thường (0644 với umask 022).
    from app.xvai.pipeline import context
    monkeypatch.setattr(context, "_UMASK", 0o022)
    ctx = JobContext.create(tmp_path, {})
    ctx.save()
    assert (ctx.job_dir / "job.json").stat().st_mode & 0o777 == 0o644
