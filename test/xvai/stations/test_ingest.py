import subprocess

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError
from app.xvai.stations import ingest
from app.xvai.stations.ingest import run_ingest, safe_name, sniff_kind


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", {})


def put(ctx, *paths):
    """Chép file vào uploads/ của job như API và CLI làm; trả đường dẫn tương đối."""
    import shutil
    out = []
    for p in paths:
        dst = ctx.job_dir / "uploads" / p.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if p.is_file():
            shutil.copyfile(p, dst)
        out.append(f"uploads/{p.name}")
    return out


def write(path, data: bytes):
    path.write_bytes(data)
    return path


@pytest.mark.parametrize("head, kind", [
    (b"\x00\x00\x00\x18ftypmp42", "ftyp"),
    (b"\x1aE\xdf\xa3\x01\x00", "ebml"),
    (b"RIFF\x00\x00\x00\x00AVI LIST", "avi"),
    (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "webp"),
    (b"\xff\xd8\xff\xe0\x00\x10JFIF", "jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"<html><body>", None),
])
def test_sniff_kind(tmp_path, head, kind):
    assert sniff_kind(write(tmp_path / "f", head + b"\x00" * 32)) == kind


def test_safe_name():
    assert safe_name(3, "MP4") == "src_03.mp4"


def test_rejects_fake_extension(ctx, tmp_path):
    fake = write(tmp_path / "video.mp4", b"<html>not a video</html>" * 10)
    with pytest.raises(StationError, match="Không có clip hay ảnh nào dùng được"):
        run_ingest(ctx, {"files": put(ctx, fake)})
    assert ctx.data["ingest"]["rejected"][0]["name"] == "video.mp4"


@pytest.mark.ffmpeg
def test_rejects_unknown_extension(ctx, tmp_path, media):
    png = media.image("a.png")
    exe = write(tmp_path / "x.exe", png.read_bytes())
    with pytest.raises(StationError):
        run_ingest(ctx, {"files": put(ctx, exe)})
    assert "đuôi" in ctx.data["ingest"]["rejected"][0]["reason_vi"]


@pytest.mark.ffmpeg
def test_oversize_rejected(ctx, media, monkeypatch):
    monkeypatch.setitem(ingest.load_config(), "max_bytes", 10)
    with pytest.raises(StationError):
        run_ingest(ctx, {"files": put(ctx, media.image("a.png"))})
    assert "dung lượng" in ctx.data["ingest"]["rejected"][0]["reason_vi"]


@pytest.mark.ffmpeg
def test_missing_file_rejected_not_crash(ctx, tmp_path, media):
    ok = media.image("a.png")
    run_ingest(ctx, {"files": put(ctx, tmp_path / "khong_co.mp4", ok)})
    assert len(ctx.data["ingest"]["media"]) == 1
    assert ctx.data["ingest"]["rejected"][0]["name"] == "khong_co.mp4"


@pytest.mark.ffmpeg
def test_accepts_all_allowed_types(ctx, media):
    files = [media.video("a.mp4"), media.image("b.png"), media.image("c.jpg"), media.image("d.webp")]
    for ext in ("mov", "mkv", "webm", "avi"):
        src = media.video(f"x.{ext}", seconds=1.0, audio=False) if ext != "webm" else None
        if src is None:
            src = media.root / "x.webm"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=size=320x240:rate=25", "-t", "1", "-c:v", "libvpx-vp9", str(src)], check=True)
        files.append(src)
    result = run_ingest(ctx, {"files": put(ctx, *files)})
    items = ctx.data["ingest"]["media"]
    assert len(items) == 8 and not ctx.data["ingest"]["rejected"]
    assert [m["kind"] for m in items].count("image") == 3
    for m in items:
        assert ctx.resolve(m["path"]).is_file() and m["source"] == "file"
        if m["kind"] == "video":
            assert m["path"].endswith(".mp4") and m["fps"] == pytest.approx(30, abs=0.01)
            assert m["duration"] > 0.5
    assert result.fallback is None


@pytest.mark.ffmpeg
def test_ingest_renames_to_safe_names(ctx, media):
    src = media.video("-a 'b' sản phẩm.mp4", seconds=1.0)
    run_ingest(ctx, {"files": put(ctx, src)})
    item = ctx.data["ingest"]["media"][0]
    assert item["original_name"] == "-a 'b' sản phẩm.mp4"
    assert item["path"].startswith("workspace_temp/ingest/") and "'" not in item["path"]


@pytest.mark.ffmpeg
def test_ingest_applies_rotation(ctx, media):
    src = media.video("xoay.mp4", 640, 360, 1.0, rotate=90)
    run_ingest(ctx, {"files": put(ctx, src)})
    item = ctx.data["ingest"]["media"][0]
    assert (item["width"], item["height"]) == (360, 640)


@pytest.mark.ffmpeg
def test_skips_normalize_when_already_ok(ctx, media, monkeypatch):
    src = media.video("ok.mp4", 640, 360, 1.0, rate=30)
    called = []
    monkeypatch.setattr(ingest, "normalize_video", lambda *a, **k: called.append(a))
    run_ingest(ctx, {"files": put(ctx, src)})
    assert called == []


@pytest.mark.ffmpeg
def test_normalize_when_fps_differs(ctx, media):
    src = media.video("p25.mp4", 640, 360, 1.0, rate=25)
    run_ingest(ctx, {"files": put(ctx, src)})
    assert ctx.data["ingest"]["media"][0]["fps"] == pytest.approx(30, abs=0.01)


@pytest.mark.ffmpeg
def test_files_param_accepts_single_string(ctx, media):
    run_ingest(ctx, {"files": put(ctx, media.image("a.png"))[0]})
    assert len(ctx.data["ingest"]["media"]) == 1


def test_no_inputs_at_all(ctx):
    with pytest.raises(StationError):
        run_ingest(ctx, {"files": [], "links": ""})


@pytest.mark.ffmpeg
@pytest.mark.parametrize("how", ["absolute", "dotdot"])
def test_paths_outside_job_rejected(ctx, media, how):
    # Lỗi C1: đường dẫn tuyệt đối ngoài job từng được chép vào job (đọc file tùy ý qua API).
    src = media.image("bi_mat.png")
    path = str(src) if how == "absolute" else "../../bi_mat.png"
    with pytest.raises(StationError):
        run_ingest(ctx, {"files": [path]})
    assert ctx.data["ingest"]["rejected"][0]["reason_vi"] == "Đường dẫn không hợp lệ"
    assert not list((ctx.job_dir / "workspace_temp").rglob("src_*"))
