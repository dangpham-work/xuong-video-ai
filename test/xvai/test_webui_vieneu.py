"""VieNeu TTS provider discovery in the actual Streamlit page."""

from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from app.config import config
from app.xvai import vieneu_tts


def test_vieneu_provider_and_server_voices_are_visible(monkeypatch):
    monkeypatch.setattr(config, "ui", dict(config.ui, voice_mode="tts", tts_server="kokoro",
                                            voice_name="kokoro:af_heart"))
    monkeypatch.setattr(config, "kokoro", {"base_url": "http://localhost:8880/v1",
                                             "api_key": "", "model_id": "kokoro", "voices": []})
    monkeypatch.setattr(config, "vieneu", {"base_url": "http://localhost:8000", "api_key": ""}, raising=False)
    monkeypatch.setattr(config, "save_config", Mock())
    monkeypatch.setattr(config, "try_save_config", Mock(return_value=True))
    get_voices = Mock(return_value=["vieneu:Trúc Ly", "vieneu:Thái Sơn"])
    monkeypatch.setattr(vieneu_tts, "get_voices", get_voices)

    ui = AppTest.from_file(str(Path(__file__).parents[2] / "webui/Main.py"), default_timeout=30)
    ui.session_state["ui_language"] = "zh"
    ui.run()

    assert not ui.exception
    provider = next(item for item in ui.selectbox
                    if str(item.key).startswith("tts_server_select_"))
    assert "VieNeu TTS" in provider.options
    provider.set_value("vieneu").run()
    voices = next(item for item in ui.selectbox
                  if str(item.key).startswith("speech_synthesis_select_vieneu_"))
    assert voices.value == "vieneu:Trúc Ly"
    assert "Thái Sơn" in voices.options
    get_voices.assert_called_once_with(fallback=False)
    assert not ui.exception
