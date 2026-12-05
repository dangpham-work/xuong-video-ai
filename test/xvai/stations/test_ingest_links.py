import sys
import types

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError
from app.xvai.stations import ingest
from app.xvai.stations.ingest import UnsafeLinkError, check_link, run_ingest

from .test_ingest import put


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", {})


@pytest.fixture
def public_dns(monkeypatch):
    monkeypatch.setattr(ingest, "_resolve_host", lambda host: ["93.184.216.34"])


class FakeYDL:
    calls: list = []
    make_file = None

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=True):
        FakeYDL.calls.append((url, self.opts))
        if "hong" in url:
            raise RuntimeError("HTTP Error 404")
        path = FakeYDL.make_file(self.opts["outtmpl"].replace("%(autonumber)02d", "01").replace("%(ext)s", "mp4"))
        return {"requested_downloads": [{"filepath": str(path)}]}


@pytest.fixture
def fake_ytdlp(monkeypatch, media):
    FakeYDL.calls = []

    def make(path):
        from pathlib import Path
        src = media.video("dl.mp4", 640, 360, 1.0)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(src.read_bytes())
        return path

    FakeYDL.make_file = make
    mod = types.SimpleNamespace(YoutubeDL=FakeYDL)
    monkeypatch.setitem(sys.modules, "yt_dlp", mod)
    return FakeYDL


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "-o x", "ftp://a.com/x", "http://", "javascript:alert(1)",
])
def test_rejects_non_http_scheme(url):
    with pytest.raises(UnsafeLinkError):
        check_link(url)


@pytest.mark.parametrize("ip", ["127.0.0.1", "192.168.1.2", "10.0.0.5", "::1", "169.254.169.254", "0.0.0.0"])
def test_rejects_private_hosts(monkeypatch, ip):
    monkeypatch.setattr(ingest, "_resolve_host", lambda host: [ip])
    with pytest.raises(UnsafeLinkError):
        check_link("https://video.example.com/a")


def test_accepts_public_https(public_dns):
    assert check_link("  https://www.tiktok.com/@shop/video/1  ") == "https://www.tiktok.com/@shop/video/1"


@pytest.mark.ffmpeg
def test_link_downloaded_and_probed(ctx, fake_ytdlp, public_dns):
    run_ingest(ctx, {"links": "https://www.youtube.com/watch?v=abc"})
    item = ctx.data["ingest"]["media"][0]
    assert item["source"] == "link" and item["original_name"] == "https://www.youtube.com/watch?v=abc"
    opts = fake_ytdlp.calls[0][1]
    assert opts["noplaylist"] is True and opts["merge_output_format"] == "mp4"
    assert opts["max_filesize"] == ingest.load_config()["max_bytes"]
    assert "height<=1920" in opts["format"]


@pytest.mark.ffmpeg
def test_download_error_keeps_other_media(ctx, fake_ytdlp, public_dns, media):
    img = media.image("a.png")
    result = run_ingest(ctx, {"files": put(ctx, img), "links": "https://x.com/hong\nhttps://x.com/tot"})
    assert len(ctx.data["ingest"]["media"]) == 2
    assert any("hong" in n for n in result.notes)


@pytest.mark.ffmpeg
def test_missing_ytdlp_skips_links_with_note(ctx, monkeypatch, media, public_dns):
    monkeypatch.setitem(sys.modules, "yt_dlp", None)  # import yt_dlp → ImportError
    result = run_ingest(ctx, {"files": put(ctx, media.image("a.png")), "links": ["https://x.com/v"]})
    assert result.fallback == "khong_tai_link"
    assert any("yt-dlp" in n for n in result.notes)
    assert len(ctx.data["ingest"]["media"]) == 1


def test_too_many_links(ctx, monkeypatch, public_dns):
    monkeypatch.setitem(ingest.load_config(), "max_links", 2)
    with pytest.raises(StationError, match="tối đa 2 link"):
        run_ingest(ctx, {"links": ["https://a.com/1", "https://a.com/2", "https://a.com/3"]})
