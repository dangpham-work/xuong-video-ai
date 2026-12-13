"""T5.5: `web/public/llms.txt` khớp với router `/api/open/v1`, để tài liệu cho trợ lý AI không lệch khỏi code."""

import re
from pathlib import Path

from app.xvai.saas import routes_open_api

ROOT = Path(__file__).resolve().parents[2]
LLMS = ROOT / "web" / "public" / "llms.txt"
LINE = re.compile(r"^- (GET|POST|DELETE|PUT|PATCH) (/[^\s:]*)", re.M)


def router_endpoints() -> set[tuple[str, str]]:
    out = set()
    for r in routes_open_api.router.routes:
        path = r.path.removeprefix(routes_open_api.PREFIX)
        out |= {(m, path) for m in r.methods if m != "HEAD"}
    return out


def test_llms_txt_lists_exactly_the_router_endpoints():
    listed = {(m, re.sub(r"\{[^}]+\}", "{}", p)) for m, p in LINE.findall(LLMS.read_text("utf-8"))}
    real = {(m, re.sub(r"\{[^}]+\}", "{}", p)) for m, p in router_endpoints()}
    assert listed == real


def test_llms_txt_documents_the_error_codes_and_headers():
    text = LLMS.read_text("utf-8")
    source = (ROOT / "app/xvai/saas/routes_open_api.py").read_text("utf-8") + \
        (ROOT / "app/xvai/saas/api_keys.py").read_text("utf-8")
    codes = set(re.findall(r'"([a-z]+(?:_[a-z]+)+)",\s*f?"', source)) | {"missing_api_key", "invalid_input"}
    codes -= {"not_found"}
    missing = sorted(c for c in codes if f"`{c}`" not in text)
    assert not missing, f"llms.txt thiếu mã lỗi: {missing}"
    for word in ("Idempotency-Key", "X-Xvai-Signature", "webhook_url", "inputs", "openapi.json", "succeeded"):
        assert word in text


def test_docs_page_lists_exactly_the_router_endpoints():
    """Trang /api-docs (web/src/views/ApiDocs.tsx) cũng không được lệch khỏi router."""
    tsx = (ROOT / "web/src/views/ApiDocs.tsx").read_text("utf-8")
    block = tsx[tsx.index("const ENDPOINTS"):tsx.index("];", tsx.index("const ENDPOINTS"))]
    listed = {(m, re.sub(r"\{[^}]+\}", "{}", p)) for m, p in re.findall(r'\["(GET|POST|DELETE)", "(/[^"]*)"', block)}
    real = {(m, re.sub(r"\{[^}]+\}", "{}", p)) for m, p in router_endpoints()}
    assert listed == real
