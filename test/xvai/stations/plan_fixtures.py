"""Dữ liệu ctx.data dựng tay cho test plan_sales (không chạy trạm khác)."""

from app.xvai.pipeline.context import JobContext


def make_ctx(tmp_path, media=None, variants=3, voice_seconds=20.0, scenes=True, music=2):
    c = JobContext.create(tmp_path / "jobs", inputs={})
    if media is None:
        media = [("v0.mp4", "video", 12.0), ("v1.mp4", "video", 10.0), ("v2.mp4", "video", 8.0)]
    items = []
    for name, kind, dur in media:
        p = c.temp_dir("ingest") / name
        p.write_bytes(b"x")
        items.append({"path": c.relpath(p), "kind": kind, "duration": dur, "width": 1080, "height": 1920,
                      "fps": 30.0, "has_audio": kind == "video", "source": "file", "original_name": name})
    c.data["ingest"] = {"media": items, "rejected": []}
    if scenes:
        shots = []
        for n, it in enumerate(items):
            if it["kind"] == "image":
                shots.append({"src": it["path"], "in": 0.0, "out": 3.0, "kind": "image", "crop_x": 0.5, "score": 0.0})
                continue
            t = 0.0
            while t < it["duration"] - 0.1:
                end = min(it["duration"], t + 3.0)
                shots.append({"src": it["path"], "in": t, "out": end, "kind": "video", "crop_x": 0.5,
                              "score": float(10 * n + t)})
                t = end
        c.data["scenes"] = {"shots": shots, "method": "scdet"}
    body = ["Câu một nè.", "Câu hai nè.", "Câu ba nè.", "Câu bốn."]
    c.data["script"] = {"hooks": [f"Hook số {k}" for k in range(1, variants + 1)], "body": body,
                        "cta": "Bấm giỏ hàng nhé!", "caption": "cap", "hashtags": ["#a", "#b", "#c"], "source": "mau"}
    tts_vars, cap_vars = [], []
    n_parts = 1 + len(body) + 1
    step = voice_seconds / n_parts
    for k in range(1, variants + 1):
        ids = [f"hook_{k}"] + [f"body_{i}" for i in range(1, len(body) + 1)] + ["cta"]
        timeline = [{"id": sid, "start": round(i * step, 3), "end": round((i + 1) * step - 0.1, 3)}
                    for i, sid in enumerate(ids)]
        timeline[-1]["end"] = voice_seconds
        wav = c.temp_dir("tts") / f"voice_v{k}.wav"
        wav.write_bytes(b"x")
        tts_vars.append({"variant": k, "voice": c.relpath(wav), "duration": voice_seconds, "timeline": timeline})
        lines = [{"text": f"dòng {sid}", "start": t["start"], "end": t["end"],
                  "words": [{"w": "dòng", "start": t["start"], "end": (t["start"] + t["end"]) / 2},
                            {"w": sid, "start": (t["start"] + t["end"]) / 2, "end": t["end"]}]}
                 for sid, t in zip(ids, timeline)]
        cap_vars.append({"variant": k, "lines": lines})
    c.data["tts"] = {"sentences": [], "variants": tts_vars}
    c.data["caption"] = {"variants": cap_vars, "align": "syllable"}
    songs = tmp_path / "songs"
    songs.mkdir(exist_ok=True)
    for i in range(music):
        (songs / f"bai_{i}.mp3").write_bytes(b"m" * (i + 1))
    return c, songs
