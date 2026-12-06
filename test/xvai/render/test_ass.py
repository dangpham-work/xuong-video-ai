import re

from app.xvai.pipeline.timeline import load_timeline
from app.xvai.render.ass import build_ass, load_styles, write_ass


def tl(texts, w=1080, h=1920):
    return load_timeline({
        "version": 1, "canvas": {"width": w, "height": h, "fps": 30},
        "clips": [{"src": "a.mp4", "in": 0, "out": 20}], "texts": texts,
    })


def events(ass: str) -> list[str]:
    return [line for line in ass.splitlines() if line.startswith("Dialogue:")]


def text_of(event: str) -> str:
    return event.split(",", 9)[9]


def test_ass_header_matches_canvas():
    ass = build_ass(tl([], 720, 1280))
    assert "PlayResX: 720" in ass and "PlayResY: 1280" in ass
    assert "Style: caption,Be Vietnam Pro," in ass


def test_event_times_and_style():
    ev = events(build_ass(tl([{"text": "Xin chào", "start": 1.25, "end": 3.5, "style": "hook"}])))
    assert ev == ["Dialogue: 0,0:00:01.25,0:00:03.50,hook,,0,0,0,,Xin chào"]


def test_karaoke_tags_sum_to_line_duration():
    text = {"text": "Đây là dòng sản phẩm bán chạy", "start": 2.6, "end": 5.2, "style": "caption",
            "words": [{"w": "Đây", "start": 2.6, "end": 2.9}, {"w": "là", "start": 2.9, "end": 3.1},
                      {"w": "dòng", "start": 3.1, "end": 3.4}]}
    body = text_of(events(build_ass(tl([text])))[0])
    ks = [int(k) for k in re.findall(r"\\kf(\d+)", body)]
    assert len(ks) == 7  # mỗi từ một thẻ, kể cả từ không có mốc
    assert abs(sum(ks) - 260) <= 1
    assert ks[:3] == [30, 20, 30]


def test_caption_without_words_has_no_karaoke():
    body = text_of(events(build_ass(tl([{"text": "Chào", "start": 0, "end": 1, "style": "caption"}])))[0])
    assert "\\kf" not in body


def test_keyword_highlight():
    body = text_of(events(build_ass(tl([{"text": "Chỉ 199.000đ Freeship hôm nay", "start": 0, "end": 3,
                                          "style": "caption"}])))[0])
    assert "\\fscx115\\fscy115\\c&H0000F0FF&}199.000đ" in body
    assert "\\fscx115\\fscy115\\c&H0000F0FF&}Freeship" in body
    assert "\\fscx115\\fscy115\\c&H0000F0FF&}hôm" not in body
    assert "\\fscx115\\fscy115\\c&H0000F0FF&}Chỉ" not in body


def test_single_letter_keyword_needs_number():
    body = text_of(events(build_ass(tl([{"text": "đẹp 50% k", "start": 0, "end": 1, "style": "caption"}])))[0])
    assert "&}50%" in body and "&}đẹp" not in body and "&}k" not in body


def test_compound_not_split():
    long = "Kem chống nắng dưỡng ẩm cho làn da nhạy cảm, mua ngay sản phẩm này"
    body = text_of(events(build_ass(tl([{"text": long, "start": 0, "end": 3, "style": "hook"}])))[0])
    plain = re.sub(r"\{[^}]*\}", "", body)
    lines = plain.split("\\N")
    assert len(lines) >= 3 and all(len(line) <= 26 for line in lines)
    assert not any(line.endswith("sản") for line in lines)


def test_ass_long_text_stays_in_safe_zone():
    name = "Áo khoác gió nam nữ chống nước siêu nhẹ gấp gọn bỏ túi tiện lợi"  # 60+ ký tự
    styles = load_styles()
    for style in ("hook", "caption", "price", "cta"):
        ev = events(build_ass(tl([{"text": name, "start": 0, "end": 2, "style": style}])))[0]
        plain = re.sub(r"\{[^}]*\}", "", text_of(ev))
        size_tag = re.search(r"\\fs(\d+)", text_of(ev))
        size = int(size_tag.group(1)) if size_tag else styles["styles"][style]["size"]
        for line in plain.split("\\N"):
            assert len(line) <= 26
            assert len(line) * size * 0.55 <= 1080 * (1 - 0.12) + 1


def test_vertical_margins_respect_safe_zone():
    ass = build_ass(tl([]))
    for line in ass.splitlines():
        if line.startswith("Style:"):
            parts = line.split(",")
            align, margin_v = int(parts[18]), int(parts[21])
            if align in (7, 8, 9):
                assert margin_v >= 192  # 10% của 1920
            if align in (1, 2, 3):
                assert margin_v >= 422  # 22% của 1920


def test_nfc_output():
    ass = build_ass(tl([{"text": "Gia\u0301 tô\u0301t", "start": 0, "end": 1, "style": "price"}]))
    assert "Giá tốt" in ass


def test_braces_in_text_cannot_inject_tags():
    body = text_of(events(build_ass(tl([{"text": "Mua {\\fs200}ngay", "start": 0, "end": 1,
                                          "style": "cta"}])))[0])
    assert "{\\fs200}" not in body


def test_write_ass(tmp_path):
    out = write_ass(tl([{"text": "Nhãn", "start": 0, "end": 1, "style": "label"}]), tmp_path / "s.ass")
    assert out.read_text("utf-8").startswith("[Script Info]")
