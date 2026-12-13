"""T0.9: Docker Compose bật Redis bằng biến môi trường, không cần sửa config.toml."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _enable_redis(value: str | None) -> str:
    env = {k: v for k, v in os.environ.items() if k != "MPT_APP_ENABLE_REDIS"}
    if value is not None:
        env["MPT_APP_ENABLE_REDIS"] = value
    code = "from app.config import config; print(config.app.get('enable_redis', False))"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip().splitlines()[-1]


def test_bien_moi_truong_bat_redis():
    assert _enable_redis("true") == "True"
    assert _enable_redis("1") == "True"


def test_bien_moi_truong_tat_redis():
    assert _enable_redis("false") == "False"


def test_compose_co_du_dich_vu():
    import yaml

    data = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
    services = data["services"]
    assert {"api", "webui", "redis", "vieneu"} <= set(services)
    assert services["vieneu"]["profiles"] == ["vieneu"]
    assert services["api"]["environment"]["MPT_APP_ENABLE_REDIS"] == "true"
    # chỉ mở cổng trên máy mình, không ra mạng ngoài
    for name in ("api", "webui"):
        assert all(str(p).startswith("127.0.0.1:") for p in services[name]["ports"])


def test_vieneu_la_giong_mac_dinh_cua_xuong():
    """Đăng chốt 05/12/2026: VieNeu mặc định vì Edge hỏng với giọng tiếng Việt."""
    import tomllib

    ui = tomllib.loads((ROOT / "config.example.toml").read_text(encoding="utf-8"))["ui"]
    assert ui["tts_server"] == "vieneu"
    assert ui["voice_name"] == "vieneu:Trúc Ly"
    smoke = (ROOT / "scripts" / "xvai" / "smoke_api.py").read_text(encoding="utf-8")
    assert 'parser.add_argument("--voice", default="vieneu:Trúc Ly")' in smoke


def test_compose_co_postgres():
    """T2.1: Postgres cho phần SaaS; mật khẩu lấy từ biến môi trường, cổng chỉ mở trên máy mình."""
    import yaml

    data = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
    pg = data["services"]["postgres"]
    assert pg["image"] == "postgres:16-alpine"
    assert all(str(p).startswith("127.0.0.1:") for p in pg.get("ports", []))
    assert pg["environment"]["POSTGRES_PASSWORD"].startswith("${XVAI_PG_PASSWORD")
    url = data["services"]["api"]["environment"]["XVAI_DATABASE_URL"]
    assert url.startswith("postgresql+psycopg://") and "@postgres:5432/" in url
    assert "postgres" in data["services"]["api"]["depends_on"]


def test_compose_co_worker_cpu():
    """T2.8: worker chạy job công thức ở tiến trình riêng; API chỉ đẩy job vào hàng đợi."""
    import yaml

    services = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))["services"]
    worker = services["worker-cpu"]
    assert worker["command"] == ["python3", "-m", "app.xvai.worker"]
    assert worker["environment"]["XVAI_WORKER"] == "external"
    assert services["api"]["environment"]["XVAI_WORKER"] == "external"
    assert "ports" not in worker


def _compose(*files: str, env: dict | None = None) -> dict:
    """Cấu hình compose đã gộp, như `docker compose -f … config` tính ra."""
    import json
    import shutil

    import pytest

    if not shutil.which("docker"):
        pytest.skip("máy không có docker")
    args = ["docker", "compose"] + [x for f in files for x in ("-f", f)] + ["config", "--format", "json"]
    out = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, env={**os.environ, **(env or {})})
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_compose_co_web_va_migrate():
    """T2.13: web Next.js gọi api trong mạng compose; migration chạy xong api và worker mới lên."""
    services = _compose("compose.yaml")["services"]
    web = services["web"]
    assert web["build"]["args"]["XVAI_API_URL"] == "http://api:8080"
    assert web["ports"][0]["host_ip"] == "127.0.0.1" and web["ports"][0]["target"] == 3000
    assert services["migrate"]["command"] == ["python3", "-m", "app.xvai.saas.db", "upgrade"]
    for name in ("api", "worker-cpu", "webhooks"):
        assert services[name]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert services["webhooks"]["command"] == ["python3", "-m", "app.xvai.saas.webhooks", "--every", "10"]
    assert services["api"]["environment"]["CORS_ALLOWED_ORIGINS"] == "http://127.0.0.1:3000"
    assert services["api"]["environment"]["XVAI_DEV"] == "1"  # máy mình chạy http: cookie không Secure


def test_compose_staging_bat_buoc_khoa_va_https():
    staging_env = {"XVAI_DOMAIN": "app.vidu.vn", "XVAI_PG_PASSWORD": "pg-thu", "XVAI_SEPAY_API_KEY": "k",
                   "XVAI_BANK_BIN": "970436", "XVAI_BANK_ACCOUNT": "123", "XVAI_BANK_ACCOUNT_NAME": "TEN",
                   "XVAI_SMTP_HOST": "smtp.vidu.vn", "XVAI_SMTP_USER": "u", "XVAI_SMTP_PASSWORD": "p",
                   "XVAI_MAIL_FROM": "Xưởng <no-reply@vidu.vn>",
                   "XVAI_WEBHOOK_SECRET": "goc-webhook-thu-" + "x" * 32,
                   "XVAI_KEYS_SECRET": "goc-khoa-ai-thu-" + "y" * 32}
    services = _compose("compose.yaml", "compose.staging.yaml", env=staging_env)["services"]
    api = services["api"]["environment"]
    assert api["XVAI_DEV"] == "0" and api["CORS_ALLOWED_ORIGINS"] == "https://app.vidu.vn"
    assert "xvai-local" not in api["XVAI_DATABASE_URL"]
    assert api["XVAI_PUBLIC_URL"] == "https://app.vidu.vn" and api["XVAI_SMTP_PORT"] == "587"
    assert api["XVAI_WEBHOOK_SECRET"].startswith("goc-webhook-thu-")
    # T4.5: API lưu, worker đọc khóa AI của khách: cả hai cần cùng khóa gốc.
    assert api["XVAI_KEYS_SECRET"] == services["worker-cpu"]["environment"]["XVAI_KEYS_SECRET"]
    hooks = services["webhooks"]["environment"]  # bộ gửi webhook (T5.4) cần khóa gốc và địa chỉ công khai
    assert hooks["XVAI_WEBHOOK_SECRET"].startswith("goc-webhook-thu-") and hooks["XVAI_PUBLIC_URL"] == "https://app.vidu.vn"
    assert "webui" not in services or services["webui"].get("profiles")  # Streamlit nội bộ không lên staging
    assert "ports" not in services["postgres"]  # database không mở cổng ra ngoài


def test_compose_staging_thieu_khoa_thi_bao_loi():
    import shutil

    import pytest

    if not shutil.which("docker"):
        pytest.skip("máy không có docker")
    env = {k: v for k, v in os.environ.items() if not k.startswith("XVAI_")}
    out = subprocess.run(["docker", "compose", "-f", "compose.yaml", "-f", "compose.staging.yaml", "config", "-q"],
                         cwd=ROOT, capture_output=True, text=True, env=env)
    assert out.returncode != 0 and "XVAI_" in out.stderr


def test_web_image_chep_thu_muc_public():
    # Next standalone không tự chép public/: thiếu dòng này thì /llms.txt (T5.5) trả 404 trên Docker.
    dockerfile = (ROOT / "web" / "Dockerfile").read_text(encoding="utf-8")
    assert "/app/public ./public" in dockerfile
