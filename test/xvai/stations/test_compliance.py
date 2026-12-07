"""T2.6 (M7): trạm `compliance` lọc từ khóa sàn TMĐT (đề bài dòng 321–325)."""

import unicodedata

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.stations.compliance import check_text, run_compliance

BASE = {"hooks": ["Áo mát nhất"], "body": ["Vải đẹp."], "cta": "Bấm giỏ hàng nhé!",
        "caption": "Áo thun", "hashtags": ["#a", "#b", "#c"], "source": "mau"}


@pytest.fixture
def ctx(tmp_path):
    def _make(**script):
        c = JobContext.create(tmp_path / "jobs", inputs={})
        c.data["script"] = {**BASE, **script}
        return c

    return _make


def test_replaces_chua_khoi():
    text, hits = check_text("Kem này chữa khỏi mụn sau 7 ngày.", replace=True)
    assert text == "Kem này hỗ trợ cải thiện mụn sau 7 ngày."
    assert hits[0]["group"] == "dieu_tri_y_te" and hits[0]["replacement"] == "hỗ trợ cải thiện"


def test_replaces_100_percent():
    text, _ = check_text("Hiệu quả 100% luôn nha.", replace=True)
    assert text == "Hiệu quả cực kỳ cao luôn nha."


def test_detects_zalo_and_phone():
    _, hits = check_text("Inbox Zalo 0912 345 678 để được giá sỉ.", replace=False)
    groups = [h["group"] for h in hits]
    assert groups.count("dieu_huong_ngoai_san") >= 2


def test_phone_removed_in_replace_mode():
    text, _ = check_text("Gọi 0912345678 nhé.", replace=True)
    assert "0912345678" not in text


def test_no_false_positive_on_compound():
    _, hits = check_text("Chất vải tốt nhất định bạn sẽ thích.", replace=False)
    assert hits == []
    _, hits = check_text("Đây là áo tốt nhất.", replace=False)
    assert [h["text"] for h in hits] == ["tốt nhất"]


def test_nfc_input_matches():
    nfd = unicodedata.normalize("NFD", "Sản phẩm số 1 thị trường")
    _, hits = check_text(nfd, replace=False)
    assert [h["text"] for h in hits] == ["số 1"]


def test_case_preserved_at_sentence_start():
    text, _ = check_text("Chữa khỏi mụn nhanh.", replace=True)
    assert text.startswith("Hỗ trợ cải thiện mụn")


def test_word_boundary_numbers():
    _, hits = check_text("Mua 1000 cái giảm thêm, size số 10.", replace=False)
    assert hits == []


def test_station_replace_mode_edits_script_and_scores(ctx):
    c = ctx(body=["Vải tốt nhất thị trường.", "Inbox Zalo shop nhé."])
    run_compliance(c, {"mode": "thay_the"})
    out = c.data["compliance"]
    assert out["mode"] == "thay_the" and out["score"] < 100 and len(out["hits"]) >= 2
    assert "tốt nhất" not in " ".join(c.data["script"]["body"]).lower()
    assert "zalo" not in " ".join(c.data["script"]["body"]).lower()


def test_station_warning_mode_keeps_text(ctx):
    c = ctx(body=["Vải tốt nhất thị trường."])
    run_compliance(c, {"mode": "canh_bao"})
    assert c.data["script"]["body"] == ["Vải tốt nhất thị trường."]
    assert c.data["compliance"]["hits"][0]["field"] == "body"


def test_score_100_when_clean(ctx):
    c = ctx()
    run_compliance(c, {"mode": "thay_the"})
    assert c.data["compliance"] == {"mode": "thay_the", "score": 100, "hits": []}


def test_hook_kept_when_replacement_too_long(ctx):
    long_hook = "x" * 60 + " tốt nhất"
    c = ctx(hooks=[long_hook])
    res = run_compliance(c, {"mode": "thay_the"})
    assert len(c.data["script"]["hooks"][0]) <= 69
    assert c.data["compliance"]["hits"] and res.notes


def test_no_script_is_noop(tmp_path):
    c = JobContext.create(tmp_path / "jobs", inputs={})
    res = run_compliance(c, {})
    assert c.data["compliance"]["hits"] == [] and res.fallback == "khong_co_kich_ban"
