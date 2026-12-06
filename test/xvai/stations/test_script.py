import json

import pytest

from app.xvai.stations.script import (
    ScriptInvalid,
    SalesScript,
    parse_script,
    pick_category,
    target_chars,
    template_script,
)

GOOD = {
    "hooks": ["Áo này mặc mát thật sự", "Đừng mua áo thun khi chưa xem cái này"],
    "body": ["Vải cotton thoáng.", "Form rộng dễ mặc.", "Giặt không xù lông."],
    "cta": "Bấm giỏ hàng chốt ngay nhé!",
    "caption": "Áo thun cotton mát lạnh cho mùa hè",
    "hashtags": ["#aothun", "#thoitrang", "#sale"],
}


def test_parse_valid_json():
    s = parse_script(json.dumps(GOOD, ensure_ascii=False), variants=2)
    assert isinstance(s, SalesScript) and s.hooks == GOOD["hooks"] and len(s.body) == 3


def test_parse_repairs_trailing_comma_and_fence():
    raw = "Đây là kịch bản:\n```json\n" + json.dumps(GOOD, ensure_ascii=False)[:-1] + ",}\n```"
    raw = raw.replace('"#sale"]', '"#sale",]')
    assert parse_script(raw, variants=2).cta == GOOD["cta"]


def test_hook_over_70_rejected():
    bad = GOOD | {"hooks": ["x" * 70]}
    with pytest.raises(ScriptInvalid):
        parse_script(json.dumps(bad), variants=1)


def test_overlong_hook_dropped_when_enough_left():
    data = GOOD | {"hooks": ["y" * 80, "Hook ngắn một", "Hook ngắn hai"]}
    assert parse_script(json.dumps(data), variants=2).hooks == ["Hook ngắn một", "Hook ngắn hai"]


def test_missing_hooks_rejected():
    with pytest.raises(ScriptInvalid):
        parse_script(json.dumps(GOOD), variants=3)
    with pytest.raises(ScriptInvalid):
        parse_script("không phải json", variants=1)


def test_hashtag_normalized():
    data = GOOD | {"hashtags": ["sale hot", "#thời trang", "#sale hot", "aothun"]}
    s = parse_script(json.dumps(data, ensure_ascii=False), variants=2)
    assert s.hashtags == ["#salehot", "#thờitrang", "#aothun"]


def test_text_nfc_and_spaces():
    import unicodedata
    data = GOOD | {"cta": unicodedata.normalize("NFD", "  Chốt   đơn  ngay ")}
    assert parse_script(json.dumps(data), variants=2).cta == "Chốt đơn ngay"


def test_caption_trimmed_under_150():
    data = GOOD | {"caption": "rất đẹp " * 40}
    s = parse_script(json.dumps(data), variants=2)
    assert len(s.caption) < 150 and not s.caption.endswith(" ")


def test_template_script_without_llm():
    s = template_script("Áo thun cotton Basic", "199k", ["thấm hút mồ hôi", "form rộng"], variants=3,
                        category=None, seed=1)
    assert len(s.hooks) == 3 and len(set(s.hooks)) == 3
    assert 3 <= len(s.body) <= 6 and s.cta and s.caption and 3 <= len(s.hashtags) <= 5
    text = " ".join([*s.hooks, *s.body, s.cta, s.caption])
    assert "{" not in text and "}" not in text
    assert "Áo thun cotton Basic" in text


def test_template_without_price_never_mentions_price_slot():
    s = template_script("Nồi chiên không dầu", "", [], variants=5, category=None, seed=3)
    assert "{price}" not in " ".join([*s.hooks, *s.body, s.cta])


def test_template_is_deterministic_with_seed():
    a = template_script("Son kem lì", "129k", ["lâu trôi"], 2, None, seed=7)
    b = template_script("Son kem lì", "129k", ["lâu trôi"], 2, None, seed=7)
    c = template_script("Son kem lì", "129k", ["lâu trôi"], 2, None, seed=8)
    assert a == b and a != c


@pytest.mark.parametrize("product, cat", [
    ("Váy hoa nhí", "thoi_trang"), ("Son kem lì", "my_pham"), ("Nồi chiên không dầu", "do_gia_dung"),
    ("Bánh tráng trộn", "thuc_pham"), ("Tai nghe bluetooth", "dien_tu"), ("Bút bi", "chung"),
])
def test_template_category_by_keyword(product, cat):
    assert pick_category(product) == cat


@pytest.mark.parametrize("seconds", [15, 30, 45])
def test_template_length_matches_duration(seconds):
    s = template_script("Áo thun cotton", "199k", ["mát"], 1, None, seed=2, duration=seconds)
    spoken = len(s.hooks[0]) + sum(len(x) for x in s.body) + len(s.cta)
    assert abs(spoken - target_chars(seconds)) <= 0.2 * target_chars(seconds)


def test_target_chars():
    assert target_chars(30) == 450


def test_product_lowercased_mid_sentence_only():
    from app.xvai.stations.script import _fill
    v = {"product": "Áo thun Basic"}
    assert _fill("Mua {product} ngay", v) == "Mua áo thun Basic ngay"
    assert _fill("{product} đẹp", v) == "Áo thun Basic đẹp"
    assert _fill("Mua {product} ngay", {"product": "JBL Go 3"}) == "Mua JBL Go 3 ngay"
