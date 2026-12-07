import json

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.stations import script
from app.xvai.stations.script import build_prompt, run_script

GOOD = {
    "hooks": ["Hook một nè", "Hook hai nè"],
    "body": ["Câu một.", "Câu hai.", "Câu ba."],
    "cta": "Chốt đơn ngay!",
    "caption": "Áo đẹp",
    "hashtags": ["#a", "#b", "#c"],
}
PARAMS = {"product": "Áo thun cotton", "price": "199k", "highlights": "mát\nform rộng", "variants": 2}


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", inputs={})


@pytest.fixture
def llm(monkeypatch):
    calls = []
    replies = []

    def fake(prompt):
        calls.append(prompt)
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(script, "llm_configured", lambda: True)
    monkeypatch.setattr(script, "_call_llm", fake)
    return calls, replies


def test_no_llm_uses_template(ctx, monkeypatch):
    monkeypatch.setattr(script, "llm_configured", lambda: False)
    monkeypatch.setattr(script, "_call_llm", lambda p: pytest.fail("không được gọi LLM"))
    result = run_script(ctx, PARAMS)
    assert result.fallback == "mau" and ctx.data["script"]["source"] == "mau"
    assert len(ctx.data["script"]["hooks"]) == 2


def test_llm_valid_json_used(ctx, llm):
    calls, replies = llm
    replies.append(json.dumps(GOOD, ensure_ascii=False))
    result = run_script(ctx, PARAMS)
    assert result.fallback is None and len(calls) == 1
    assert ctx.data["script"]["source"] == "llm" and ctx.data["script"]["cta"] == "Chốt đơn ngay!"


def test_llm_bad_json_retries_once_then_template(ctx, llm):
    calls, replies = llm
    replies += ["rác", "vẫn rác"]
    result = run_script(ctx, PARAMS)
    assert len(calls) == 2 and "JSON" in calls[1]
    assert result.fallback == "mau_sau_loi_llm" and ctx.data["script"]["source"] == "mau"
    assert result.notes


def test_llm_bad_then_good(ctx, llm):
    calls, replies = llm
    replies += ["rác", json.dumps(GOOD)]
    assert run_script(ctx, PARAMS).fallback is None and len(calls) == 2


def test_llm_exception_falls_back(ctx, llm):
    calls, replies = llm
    replies.append(ConnectionError("mạng hỏng"))
    result = run_script(ctx, PARAMS)
    assert result.fallback == "mau_sau_loi_llm" and len(calls) == 1
    assert any("mạng hỏng" in n for n in result.notes)


def test_prompt_contains_inputs_and_target_length():
    p = build_prompt("Áo thun cotton", "199k", ["mát", "form rộng"], variants=3, duration=30)
    assert "Áo thun cotton" in p and "199k" in p and "450" in p and "form rộng" in p and "3" in p


def test_prompt_loaded_from_yaml(monkeypatch):
    monkeypatch.setattr(script, "load_prompts",
                        lambda: {"script_system": "HỆ $variants", "script_user": "NGƯỜI $product", "script_repair": "x"})
    assert build_prompt("Áo", "", [], 2, 30) == "HỆ 2\n\nNGƯỜI Áo"


def test_variants_out_of_range_rejected(ctx, monkeypatch):
    from app.xvai.pipeline.station import StationError
    monkeypatch.setattr(script, "llm_configured", lambda: False)
    with pytest.raises(StationError):
        run_script(ctx, PARAMS | {"variants": 6})
    with pytest.raises(StationError):
        run_script(ctx, PARAMS | {"product": "  "})


def test_llm_configured_reads_config(monkeypatch):
    from app.config import config
    monkeypatch.setitem(config.app, "llm_provider", "openai")
    monkeypatch.setitem(config.app, "openai_api_key", "")
    assert script.llm_configured() is False
    monkeypatch.setitem(config.app, "llm_provider", "")
    assert script.llm_configured() is False


def test_llm_error_string_is_a_failure_not_bad_json(ctx, monkeypatch):
    # Lỗi I2: _generate_response của repo gốc trả "Error: …" thay vì ném lỗi, nên
    # trạm gọi LLM trả phí lần hai và ghi nhầm "sai cấu trúc".
    from app.services import llm as base_llm
    calls = []

    def fake(prompt):
        calls.append(prompt)
        return "Error: 401 Incorrect API key"

    monkeypatch.setattr(script, "llm_configured", lambda: True)
    monkeypatch.setattr(base_llm, "_generate_response", fake)
    result = run_script(ctx, PARAMS)
    assert len(calls) == 1
    assert result.fallback == "mau_sau_loi_llm"
    assert any(n.startswith("Gọi LLM lỗi") and "401" in n for n in result.notes)


@pytest.mark.parametrize("key, value", [("hooks", "Mua ngay đi"), ("body", "Câu một. Câu hai. Câu ba."),
                                        ("hashtags", "#a #b #c")])
def test_parse_rejects_string_where_list_expected(key, value):
    # Lỗi I3: chuỗi bị tách thành từng ký tự rồi vẫn qua kiểm tra.
    data = GOOD | {key: value}
    with pytest.raises(script.ScriptInvalid):
        script.parse_script(json.dumps(data, ensure_ascii=False), 1)
