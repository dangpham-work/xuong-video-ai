"""Chạy API cho test giao diện (Playwright) của web app. Không dùng cho máy thật.

- Database: tạo lại `<tên>_e2e` trên máy chủ Postgres trong `XVAI_TEST_DATABASE_URL`, rồi migrate.
- Job ghi vào thư mục tạm, không đụng `storage/xvai_jobs/`.
- Webhook Sepay dùng khóa thử `e2e-sepay-key`; tài khoản ngân hàng là số giả.
- `--fake-runner`: không chạy đường ống thật (TTS, dựng video đã có test riêng); đánh dấu từng trạm
  theo nhịp, tạo video mẫu nhỏ bằng FFmpeg rồi quyết toán credit như job thật. Test giao diện chỉ
  kiểm giao diện, nên không phụ thuộc mạng hay máy mạnh.
Cách chạy: `uv run python scripts/xvai/e2e_api.py --port 8090` (Playwright tự gọi).
"""

from __future__ import annotations

import argparse
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _fresh_database(base_url: str) -> str:
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = make_url(base_url)
    name = f"{url.database}_e2e"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    return url.set(database=name).render_as_string(hide_password=False)


FAKE_SCRIPT = {"hooks": ["Đừng mua áo khi chưa xem video này", "Mặc cả ngày không bí", "Ai hay nóng xem ngay"],
               "body": ["Mình mặc cả ngày không thấy bí.", "Đây là chiếc áo tốt nhất trong tủ.", "Giá chỉ 199k."],
               "cta": "Bấm giỏ hàng để chọn size nhé!", "caption": "Áo thun mặc là mê",
               "hashtags": ["#thoitrang", "#outfit", "#review"], "source": "mau"}


def _fake_run(job_dir: Path, step_seconds: float) -> None:
    from app.xvai.pipeline.context import JobContext, StationState
    from app.xvai.saas.jobs_sync import expected_steps, on_job_finished

    ctx = JobContext.load(job_dir)
    steps = expected_steps(ctx) or []
    for name in steps:
        if name in ctx.stations and ctx.stations[name].status in ("done", "skipped"):
            continue  # chạy tiếp sau khi duyệt hoặc sửa nhanh: như bộ chạy thật
        if (job_dir / "cancel").exists():  # khách bấm hủy (T6.3): dừng trước trạm kế như bộ chạy thật
            break
        ctx.stations[name] = StationState(status="running")
        ctx.save()
        time.sleep(step_seconds)
        if name == "script":
            ctx.data["script"] = dict(FAKE_SCRIPT, hooks=FAKE_SCRIPT["hooks"][:int(ctx.inputs.get("variants") or 1)])
        if name == "review" and ctx.inputs.get("review_script") and not (ctx.data.get("review") or {}).get("approved"):
            ctx.data["review"] = {"waiting": True}  # như trạm review thật: dừng chờ khách duyệt (T6.1)
            ctx.stations[name] = StationState(status="pending", notes=["Chờ bạn duyệt kịch bản"])
            ctx.save()
            on_job_finished(job_dir)
            return
        if name == steps[-1]:
            _fake_outputs(ctx, job_dir)  # như trạm export thật: ghi file và data trước khi báo xong
        ctx.stations[name] = StationState(status="done", ended_at=datetime.now(UTC).isoformat(timespec="seconds"))
        ctx.save()
    on_job_finished(job_dir)


def _fake_outputs(ctx, job_dir: Path) -> None:
    out = job_dir / "output"
    out.mkdir(exist_ok=True)
    for k in range(1, int(ctx.inputs.get("variants") or 1) + 1):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=270x480:rate=15:duration=2",
                        "-f", "lavfi", "-i", "sine=frequency=330:duration=2", "-shortest", "-pix_fmt", "yuv420p",
                        str(out / f"v{k}.mp4")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"v{k}.mp4"), "-frames:v", "1",
                        str(out / f"v{k}.jpg")], check=True)
        (out / f"subtitles_v{k}.ass").write_text("[Script Info]\n", encoding="utf-8")
    script = ctx.data.get("script") or {}
    (out / "caption.txt").write_text(f"{script.get('caption', '')}\n", encoding="utf-8")
    (out / "bao_cao.md").write_text("# Báo cáo\n", encoding="utf-8")
    ctx.data["export"] = {"files": sorted(p.name for p in out.iterdir())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--web-origin", default="http://127.0.0.1:3100")
    parser.add_argument("--fake-runner", action="store_true")
    parser.add_argument("--step-seconds", type=float, default=0.3)
    args = parser.parse_args()
    base = os.environ.get("XVAI_TEST_DATABASE_URL")
    if not base:
        print("Thiếu XVAI_TEST_DATABASE_URL (Postgres để chạy test)", file=sys.stderr)
        return 2
    db_url = _fresh_database(base)
    # Thư ghi ra file để Playwright đọc link (web/e2e/helpers.ts dùng cùng đường dẫn).
    mail_dir = Path(tempfile.gettempdir()) / f"xvai-e2e-mail-{args.port}"
    shutil.rmtree(mail_dir, ignore_errors=True)
    os.environ.update({
        # Lớp chặn Origin của repo gốc (asgi.py) chỉ nhận cùng origin hoặc origin khai báo ở đây.
        "CORS_ALLOWED_ORIGINS": args.web_origin,
        "XVAI_DATABASE_URL": db_url, "XVAI_DEV": "1", "XVAI_SEPAY_API_KEY": "e2e-sepay-key",
        "XVAI_BANK_BIN": "970436", "XVAI_BANK_ACCOUNT": "0000000000", "XVAI_BANK_ACCOUNT_NAME": "XUONG VIDEO AI E2E",
        "XVAI_PUBLIC_URL": args.web_origin, "XVAI_MAIL_DIR": str(mail_dir),
        "XVAI_WEBHOOK_SECRET": "khoa-goc-webhook-chi-dung-cho-e2e-0123456789",
        "XVAI_KEYS_SECRET": "khoa-goc-ma-hoa-khoa-ai-chi-dung-cho-e2e-0123456789",
    })
    from alembic import command

    from app.xvai.saas.db import alembic_config

    command.upgrade(alembic_config(db_url), "head")
    from app.xvai import api as xvai_api

    # /tmp thường là tmpfs (nằm trong RAM). Đường dẫn cố định, dọn lúc khởi động và lúc tắt: lần chạy
    # bị kill (Playwright tắt server bằng tín hiệu) cũng không để lại rác. Mỗi lúc chỉ một API thử (cổng cố định).
    jobs_root = Path(tempfile.gettempdir()) / f"xvai-e2e-jobs-{args.port}"
    shutil.rmtree(jobs_root, ignore_errors=True)
    jobs_root.mkdir()
    atexit.register(shutil.rmtree, jobs_root, True)
    xvai_api.JOBS_ROOT = jobs_root
    if args.fake_runner:
        xvai_api._schedule = lambda job_dir: threading.Thread(
            target=_fake_run, args=(Path(job_dir), args.step_seconds), daemon=True).start()
        from app.xvai import vieneu_tts, voice_clone

        # Máy CI không có model Whisper và VieNeu; phần nghe câu đồng ý có test riêng (test_voices.py).
        voice_clone.check_consent = lambda sample: "(test giao diện)"
        vieneu_tts.get_voices = lambda **kw: ["vieneu:Trúc Ly", "vieneu:Ngọc Linh"]
        from app.services import voice

        def _fake_tts(text, voice_name, voice_rate, voice_file, **kw):  # nghe thử: file giả, không gọi VieNeu
            Path(voice_file).write_bytes(b"ID3" + bytes(64))
            return object()

        voice.tts = _fake_tts
        from app.xvai.saas import ai_keys

        # Khóa AI của khách (T4.5): không gọi Gemini/OpenAI thật; khóa có chữ "tot" coi là dùng được.
        ai_keys._try_key = lambda provider, key: None if "tot" in key else "API key not valid"
    import uvicorn

    from app.asgi import app

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
