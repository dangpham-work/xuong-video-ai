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
