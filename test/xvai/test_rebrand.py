"""T0.3: đổi tên Xưởng Video AI và dọn link tài trợ (Kế hoạch 0, mục 4)."""

import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READMES = [ROOT / "README.md", ROOT / "README-en.md", ROOT / "README-ja.md"]
SPONSOR_DOMAINS = [
    "shengsuanyun.com", "infistar.cc", "apixo.ai", "apinebula.ai", "ucloud.cn",
    "runninghub.ai", "metaso.cn", "apimart.ai", "openlux.ai", "reccloud.cn",
    "picwish.cn", "bach.art", "mangodisk.app", "bestvirtualgoods.com",
    "api-route.com", "wavespeed.ai", "volcengine.com/activity", "kimi.com", "kimi.ai",
    "aigei.com", "ofox.ai", "useapi.net", "runcrate.ai",
]
TRACKING = re.compile(r"[?&](utm_[a-z]+|aff|track_id)=")


def _read(path: Path) -> str:
    return unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))


def _webui_files():
    return [p for p in (ROOT / "webui").rglob("*") if p.suffix in {".py", ".json"}]


def test_readme_khong_con_link_tai_tro():
    for path in READMES:
        if not path.exists():
            continue
        text = _read(path)
        found = [d for d in SPONSOR_DOMAINS if d in text]
        assert not found, f"{path.name} còn tên miền tài trợ: {found}"
        assert not TRACKING.search(text), f"{path.name} còn tham số theo dõi"


def test_readme_tieng_viet_giu_ghi_cong():
    text = _read(ROOT / "README.md")
    assert "Xưởng Video AI" in text
    assert "MoneyPrinterTurbo" in text
    assert "MIT" in text


def test_webui_khong_con_tham_so_theo_doi():
    offenders = [p.relative_to(ROOT).as_posix() for p in _webui_files()
                 if TRACKING.search(_read(p))]
    assert not offenders, f"còn utm_/aff=/track_id= trong: {offenders}"


def test_tieu_de_web_ui():
    assert 'page_title="Xưởng Video AI"' in _read(ROOT / "webui" / "Main.py")


def test_license_giu_ban_quyen_goc():
    assert "Copyright (c) 2024 Harry" in _read(ROOT / "LICENSE")
