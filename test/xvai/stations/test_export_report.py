"""T2.7 (M8): nhãn AI trong metadata MP4 và báo cáo đủ (đề bài dòng 327–330)."""

import json
import subprocess

import pytest

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.pipeline.timeline import load_timeline
from app.xvai.render.runner import render_timeline
from app.xvai.stations import plan_sales
from app.xvai.stations.export import load_labels, run_export


def _tags(path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["format"].get("tags", {})


def _timeline(meta):
    return load_timeline({"version": 1, "canvas": {"width": 360, "height": 640, "fps": 30},
                          "clips": [{"src": "a.mp4", "in": 0, "out": 1.0}], "metadata": meta})


@pytest.mark.ffmpeg
def test_mp4_metadata_has_ai_label_when_on(media, tmp_path):
    media.video("a.mp4", 360, 640, 1.5)
    text = load_labels()["ai_metadata"]
    res = render_timeline(_timeline({"ai_disclosure": text}), tmp_path, tmp_path / "v1.mp4", encoder="libx264")
    assert _tags(res.video).get("comment") == text


@pytest.mark.ffmpeg
def test_mp4_clean_when_off(media, tmp_path):
    media.video("a.mp4", 360, 640, 1.5)
    res = render_timeline(_timeline({}), tmp_path, tmp_path / "v1.mp4", encoder="libx264")
    assert "comment" not in _tags(res.video)


def test_label_texts_come_from_yaml():
    labels = load_labels()
    assert labels["ai_label_text"] == "Video có sử dụng AI"
    assert plan_sales.ai_label_text() == labels["ai_label_text"]
    assert labels["ai_metadata"]


def _ctx(tmp_path, compliance=None):
    c = JobContext.create(tmp_path / "jobs", inputs={}, recipe_id="ban_hang_tu_clip")
    c.data["script"] = {"caption": "Áo", "hashtags": ["#a"]}
    c.data["render"] = {"videos": []}
    c.stations["script"] = StationState(status="done", started_at="2026-12-08T10:00:00+00:00",
                                        ended_at="2026-12-08T10:00:02.5+00:00")
    if compliance is not None:
        c.data["compliance"] = compliance
    return c


def test_report_has_station_durations(tmp_path):
    c = _ctx(tmp_path)
    run_export(c, {})
    assert "| script | xong | 2,5 giây |" in (c.job_dir / "output" / "bao_cao.md").read_text("utf-8")


def test_report_has_compliance_result(tmp_path):
    c = _ctx(tmp_path, {"mode": "thay_the", "score": 65, "hits": [
        {"field": "body", "text": "chữa khỏi", "group": "dieu_tri_y_te", "replacement": "hỗ trợ cải thiện"}]})
    run_export(c, {})
    report = (c.job_dir / "output" / "bao_cao.md").read_text("utf-8")
    assert "## Kiểm từ khóa sàn" in report and "Điểm an toàn: 65/100" in report
    assert "«chữa khỏi» → «hỗ trợ cải thiện» (Tính năng điều trị y tế)" in report
    meta = json.loads((c.job_dir / "output" / "metadata.json").read_text("utf-8"))
    assert meta["compliance"]["score"] == 65


def test_report_without_compliance_says_skipped(tmp_path):
    c = _ctx(tmp_path)
    run_export(c, {})
    assert "Không chạy kiểm từ khóa" in (c.job_dir / "output" / "bao_cao.md").read_text("utf-8")
