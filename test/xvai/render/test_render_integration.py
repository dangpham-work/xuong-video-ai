import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from app.xvai.pipeline.timeline import load_timeline
from app.xvai.render import runner
from app.xvai.render.probe import probe
from app.xvai.render.runner import RenderError, pick_encoder, render_timeline

pytestmark = pytest.mark.ffmpeg


def ffprobe(path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def streams(info, kind):
    return [s for s in info["streams"] if s["codec_type"] == kind]


def small(clips, **extra):
    return load_timeline({"version": 1, "canvas": {"width": 360, "height": 640, "fps": 30},
                          "clips": clips, **extra})


def test_probe_reads_video_and_image(media):
    v = probe(media.video("a.mp4", 640, 360, 3.0))
    assert (v.width, v.height, v.has_audio) == (640, 360, True)
    assert v.duration == pytest.approx(3.0, abs=0.1)
    i = probe(media.image("p.png", 500, 300))
    assert (i.width, i.height, i.has_audio) == (500, 300, False)


def test_render_full_hd_outputs_spec(media, tmp_path):
    media.video("a.mp4", 640, 360, 4.0)
    media.tone("voice.wav", 3.0)
    t = load_timeline({"version": 1, "clips": [{"src": "a.mp4", "in": 0.5, "out": 3.5}],
                       "audio": {"voice": "voice.wav"},
                       "texts": [{"text": "Giá chỉ 199.000đ", "start": 0, "end": 3, "style": "price"}]})
    res = render_timeline(t, tmp_path, tmp_path / "output" / "v1.mp4", encoder="libx264")
    info = ffprobe(res.video)
    v, a = streams(info, "video")[0], streams(info, "audio")[0]
    assert (v["width"], v["height"], v["codec_name"], v["r_frame_rate"]) == (1080, 1920, "h264", "30/1")
    assert a["codec_name"] == "aac"
    assert float(info["format"]["duration"]) == pytest.approx(3.0, abs=1 / 30 + 0.03)
    assert res.encoder == "libx264" and res.seconds > 0


def test_render_is_deterministic(media, tmp_path):
    media.video("a.mp4", 640, 360, 3.0)
    media.image("p.png")
    t = small([{"src": "a.mp4", "in": 0, "out": 2, "transition": "fade", "zoom": 0.05},
               {"src": "p.png", "in": 0, "out": 1.5, "fit": "blur"}],
              texts=[{"text": "Mua ngay hôm nay", "start": 0, "end": 3, "style": "caption",
                      "words": [{"w": "Mua", "start": 0, "end": 0.5}]}],
              audio={"source_volume": 0.3})
    one = render_timeline(t, tmp_path, tmp_path / "o1.mp4", encoder="libx264").video
    two = render_timeline(t, tmp_path, tmp_path / "o2.mp4", encoder="libx264").video
    assert hashlib.md5(one.read_bytes()).hexdigest() == hashlib.md5(two.read_bytes()).hexdigest()


def test_render_full_audio_mix_is_deterministic(media, tmp_path, monkeypatch):
    for k, source in enumerate(["testsrc2", "smptehdbars", "mandelbrot"]):
        media.video(f"s{k}.mp4", 640, 360, 6.0, source=source)
    media.tone("voice.wav", 6.0)
    media.tone("music.wav", 2.0, freq=600)
    clips = [{"src": f"s{i % 3}.mp4", "in": 1.5 * (i % 3), "out": 1.5 * (i % 3) + 1.6,
              "transition": "fade" if i % 2 == 0 else "none"} for i in range(5)]
    clips[-1]["transition"] = "none"
    t = small(clips, audio={"source_volume": 0.2, "voice": "voice.wav", "music": "music.wav"})
    steps: list[dict[str, str]] = []  # chẩn đoán: md5 mọi file trung gian, theo thứ tự tạo
    real_run = runner._run

    def logged_run(args, deadline, timeout):
        real_run(args, deadline, timeout)
        for d in {Path(a).parent for a in args if ".render_" in a}:
            for f in sorted(d.glob("*")):
                steps[-1].setdefault(f.name, hashlib.md5(f.read_bytes()).hexdigest()[:8])

    monkeypatch.setattr(runner, "_run", logged_run)
    outs = []
    for k in range(3):
        steps.append({})
        outs.append(render_timeline(t, tmp_path, tmp_path / f"o{k}.mp4", encoder="libx264").video)
    md5s = [hashlib.md5(o.read_bytes()).hexdigest() for o in outs]
    if len(set(md5s)) > 1:
        i = next(k for k, m in enumerate(md5s) if m != md5s[0])
        odd = outs[i]
        first = [f"{n}={h}|{steps[i].get(n)}" for n, h in steps[0].items() if steps[i].get(n) != h]
        report = [f"file trung gian lệch ({len(first)}/{len(steps[0])}): " + "; ".join(first[:12]), *(_stream_hashes(o) for o in outs), _frame_diff(outs[0], odd),
                  _packet_diff(outs[0], odd, "0:v", decode=True), _packet_diff(outs[0], odd, "0:v"),
                  _packet_diff(outs[0], odd, "0:a")]
        pytest.fail("\n".join(report))


def _frames(path) -> list[str]:
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v", "-f", "framemd5", "-"],
                         capture_output=True, text=True)
    return [line.split(",")[-1].strip() for line in out.stdout.splitlines() if not line.startswith("#")]


def _frame_diff(a, b) -> str:
    fa, fb = _frames(a), _frames(b)
    diff = [i for i, (x, y) in enumerate(zip(fa, fb)) if x != y]
    return f"khung: {len(fa)} / {len(fb)}, lệch {len(diff)}: {diff[:40]}"


def _packet_diff(a, b, stream: str, decode: bool = False) -> str:
    """Chẩn đoán: các dòng framemd5 (dts, pts, duration, size, hash) khác nhau giữa hai file."""
    def lines(p):
        codec = [] if decode else ["-c", "copy"]
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", stream, *codec, "-f", "framemd5", "-"],
                             capture_output=True, text=True)
        return [x for x in out.stdout.splitlines() if not x.startswith("#")]
    la, lb = lines(a), lines(b)
    diff = [f"{i}: {x} | {y}" for i, (x, y) in enumerate(zip(la, lb)) if x != y]
    kind = "giải mã" if decode else "gói"
    return f"{stream} {kind}: {len(la)} / {len(lb)}, lệch {len(diff)}\n  " + "\n  ".join(diff[:12])


def _stream_hashes(path) -> str:
    """Chẩn đoán khi md5 lệch (chỉ thấy trên CI): luồng nào khác nhau."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0", "-c", "copy",
                          "-f", "streamhash", "-hash", "md5", "-"], capture_output=True, text=True)
    return f"{path.name}: {out.stdout.strip()}"


def test_render_handles_hostile_filenames(media, tmp_path):
    media.video("-clip sản phẩm 'mới'.mp4", 640, 360, 2.0)
    t = small([{"src": "-clip sản phẩm 'mới'.mp4", "in": 0, "out": 1.5}],
              texts=[{"text": "Thử", "start": 0, "end": 1, "style": "hook"}])
    out_dir = tmp_path / "ra: 'x' [1]"
    out_dir.mkdir()
    res = render_timeline(t, tmp_path, out_dir / "v.mp4", encoder="libx264")
    assert res.video.is_file() and res.ass.is_file()


def test_render_clip_without_audio(media, tmp_path):
    media.video("mute.mp4", 640, 360, 3.0, audio=False)
    media.tone("voice.wav", 2.0)
    t = small([{"src": "mute.mp4", "in": 0, "out": 2.5}], audio={"voice": "voice.wav", "source_volume": 0.5})
    info = ffprobe(render_timeline(t, tmp_path, tmp_path / "o.mp4", encoder="libx264").video)
    assert streams(info, "audio")
    assert float(info["format"]["duration"]) == pytest.approx(2.5, abs=0.07)


@pytest.mark.parametrize("fit", ["cover", "blur", "crop"])
def test_render_fit_modes_produce_canvas_size(media, tmp_path, fit):
    media.video("ngang.mp4", 640, 360, 2.0)
    media.image("doc.png", 300, 600)
    media.image("ngang.png", 600, 300)
    clips = [{"src": s, "in": 0, "out": 1.0, "fit": fit, "crop_x": 0.3} for s in ("ngang.mp4", "doc.png", "ngang.png")]
    info = ffprobe(render_timeline(small(clips), tmp_path, tmp_path / f"{fit}.mp4", encoder="libx264").video)
    v = streams(info, "video")[0]
    assert (v["width"], v["height"]) == (360, 640)


def test_render_with_subtitles_writes_ass_and_timeline(media, tmp_path):
    media.video("a.mp4", 640, 360, 2.0)
    t = small([{"src": "a.mp4", "in": 0, "out": 1.5}],
              texts=[{"text": "Freeship toàn quốc", "start": 0, "end": 1.5, "style": "cta"}])
    res = render_timeline(t, tmp_path, tmp_path / "output" / "v2.mp4", encoder="libx264")
    assert res.ass.name == "subtitles_v2.ass" and res.timeline.name == "timeline_v2.json"
    assert load_timeline(res.timeline) == t
    assert "Freeship" in res.ass.read_text("utf-8")


def test_render_without_texts_has_no_ass(media, tmp_path):
    media.video("a.mp4", 640, 360, 2.0)
    res = render_timeline(small([{"src": "a.mp4", "in": 0, "out": 1}]), tmp_path, tmp_path / "v.mp4",
                          encoder="libx264")
    assert res.ass is None


def test_pick_encoder_falls_back_without_gpu(monkeypatch):
    runner._ENCODER_OK.clear()
    real_run = subprocess.run

    def fake_run(args, *a, **kw):
        if "h264_nvenc" in args:
            return subprocess.CompletedProcess(args, 1, "", "No NVENC capable devices found")
        return real_run(args, *a, **kw)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    assert pick_encoder("h264_nvenc") == "libx264"
    assert pick_encoder("libx264") == "libx264"


def test_pick_encoder_unknown_name_falls_back():
    assert pick_encoder("h264_amf") == "libx264"


def test_render_error_contains_stderr(tmp_path):
    (tmp_path / "hong.mp4").write_bytes(b"not a video")
    t = small([{"src": "hong.mp4", "in": 0, "out": 1}])
    with pytest.raises(RenderError) as err:
        render_timeline(t, tmp_path, tmp_path / "v.mp4", encoder="libx264")
    assert "ffprobe" in str(err.value) or "ffmpeg" in str(err.value)


def test_missing_source_raises_render_error(tmp_path):
    t = small([{"src": "khong_co.mp4", "in": 0, "out": 1}])
    with pytest.raises(RenderError, match="khong_co.mp4"):
        render_timeline(t, tmp_path, tmp_path / "v.mp4", encoder="libx264")


def test_probe_audio_only_file(media):
    wav = media.tone("v.wav", 2.0)
    with pytest.raises(Exception, match="luồng hình"):
        probe(wav)
    info = probe(wav, require_video=False)
    assert info.has_audio and info.duration == pytest.approx(2.0, abs=0.05) and info.width == 0


@pytest.mark.parametrize("pattern", [("none", "fade"), ("fade", "none"), ("fade", "fade"), ("none", "none")])
def test_render_mixed_transitions(media, tmp_path, pattern):
    # Lỗi đã gặp: concat rồi xfade báo "Error reinitializing filters" vì lệch timebase.
    for name in ("a.mp4", "b.mp4", "c.mp4"):
        media.video(name, 640, 360, 2.0, audio=False)
    clips = [{"src": "a.mp4", "in": 0, "out": 1.5, "transition": pattern[0]},
             {"src": "b.mp4", "in": 0, "out": 1.5, "transition": pattern[1]},
             {"src": "c.mp4", "in": 0, "out": 1.5}]
    t = small(clips)
    info = ffprobe(render_timeline(t, tmp_path, tmp_path / "o.mp4", encoder="libx264").video)
    expected = 4.5 - 0.3 * pattern.count("fade")
    assert float(info["format"]["duration"]) == pytest.approx(expected, abs=0.07)


def test_render_many_clips_with_source_audio(media, tmp_path):
    # Lỗi đã gặp: lệnh cuối mở mỗi clip một đầu vào tiếng gốc thì FFmpeg treo
    # (tái hiện với 4 nguồn khác nhau, cắt ở giữa file).
    sources = ["testsrc2", "smptehdbars", "mandelbrot", "rgbtestsrc"]
    for k, source in enumerate(sources):
        media.video(f"s{k}.mp4", 640, 360, 8.0, source=source)
    clips = [{"src": f"s{i}.mp4", "in": 3.0 * (i % 3), "out": 3.0 * (i % 3) + 1.5,
              "transition": "fade" if i == 1 else "none"} for i in range(4)]
    t = small(clips, audio={"source_volume": 0.5})
    res = render_timeline(t, tmp_path, tmp_path / "o.mp4", encoder="libx264", timeout=60)
    info = ffprobe(res.video)
    assert streams(info, "audio")
    assert float(info["format"]["duration"]) == pytest.approx(6.0 - 0.3, abs=0.07)


@pytest.mark.parametrize("transition", ["fade", "none"])
def test_render_clip_longer_than_source_holds_last_frame(media, tmp_path, transition):
    # Lỗi I1 (review cuối): clip out=4 trên nguồn 2 s thì FFmpeg "Nothing was written".
    media.video("ngan.mp4", 640, 360, 2.0)
    media.video("b.mp4", 640, 360, 3.0)
    clips = [{"src": "ngan.mp4", "in": 0, "out": 4.0, "transition": transition},
             {"src": "b.mp4", "in": 0, "out": 2.0}]
    t = small(clips, audio={"source_volume": 0.5})
    info = ffprobe(render_timeline(t, tmp_path, tmp_path / "o.mp4", encoder="libx264", timeout=60).video)
    expected = 6.0 - (0.3 if transition == "fade" else 0)
    assert float(info["format"]["duration"]) == pytest.approx(expected, abs=0.07)
    [v] = streams(info, "video")
    assert float(v["duration"]) == pytest.approx(expected, abs=0.07)
