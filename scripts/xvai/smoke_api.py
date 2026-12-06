"""Smoke test T0.2: gọi API tạo một video tiếng Việt từ clip local rồi kiểm file ra.

Chạy (API phải đang chạy, ví dụ `uv run python main.py`):
    uv run python scripts/xvai/smoke_api.py
    uv run python scripts/xvai/smoke_api.py --voice vi-VN-NamMinhNeural-Male
    uv run python scripts/xvai/smoke_api.py --recipe ban_hang_tu_clip --variants 3   # T1.12

Nếu config.toml có app.api_key thì đặt biến môi trường XVAI_API_KEY (không ghi khóa vào lệnh).
In "ĐẠT" khi video 1080×1920, có âm thanh, có phụ đề, thời lượng khớp giọng ±0,5 giây.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.xvai.smoke_checks import check_output, check_recipe_job  # noqa: E402

SAMPLES_DIR = ROOT / "test" / "resources" / "xvai"
OUT_DIR = ROOT / "storage" / "xvai-smoke"
DEFAULT_SCRIPT = (
    "Chào cả nhà! Hôm nay shop xả kho áo thun cotton, giá chỉ 199k một cái. "
    "Mua hai sp giảm thêm 50%. Shop hỗ trợ 24/7, đặt hàng ngay hôm nay nhé!"
)
TASK_COMPLETE = 1
TASK_FAILED = -1


def _headers() -> dict:
    api_key = os.getenv("XVAI_API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}


def upload_samples(base_url: str) -> list[dict]:
    materials = []
    for name in ("clip-1.mp4", "clip-2.mp4", "clip-3.mp4"):
        with open(SAMPLES_DIR / name, "rb") as fh:
            resp = requests.post(
                f"{base_url}/api/v1/video_materials",
                files={"file": (name, fh, "video/mp4")},
                headers=_headers(),
                timeout=60,
            )
        resp.raise_for_status()
        materials.append({"provider": "local", "url": resp.json()["data"]["file"]})
    return materials


def create_video(base_url: str, materials: list[dict], script: str, voice: str) -> str:
    body = {
        "video_subject": "Áo thun cotton",
        "video_script": script,
        "video_source": "local",
        "video_materials": materials,
        "video_aspect": "9:16",
        "video_count": 1,
        "voice_name": voice,
        "subtitle_enabled": True,
        "bgm_type": "",
    }
    resp = requests.post(
        f"{base_url}/api/v1/videos", json=body, headers=_headers(), timeout=60
    )
    resp.raise_for_status()
    return resp.json()["data"]["task_id"]


def wait_task(base_url: str, task_id: str, timeout_s: int) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        resp = requests.get(
            f"{base_url}/api/v1/tasks/{task_id}", headers=_headers(), timeout=30
        )
        resp.raise_for_status()
        task = resp.json()["data"]
        state = task.get("state")
        print(f"  tiến độ {task.get('progress', 0)}% (state={state})", flush=True)
        if state in (TASK_COMPLETE, TASK_FAILED):
            return task
        time.sleep(5)
    raise TimeoutError(f"job {task_id} chưa xong sau {timeout_s} giây")


def download(base_url: str, uri: str, dest: Path) -> Path:
    url = uri if uri.startswith("http") else urljoin(base_url + "/", uri.lstrip("/"))
    resp = requests.get(url, headers=_headers(), timeout=120)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def ffprobe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_streams", "-show_format", str(path)],
        check=True, capture_output=True, text=True,
    )
    return json.loads(out.stdout)


RECIPE_INPUTS = {
    "product_name": "Áo thun cotton",
    "price": "199k, mua 2 giảm 50%",
    "highlights": "Vải cotton mát, thấm hút mồ hôi\nForm rộng, mặc đi làm đi chơi đều đẹp\nGiặt máy không nhão",
    "duration": 30,
}


def run_recipe(base_url: str, recipe: str, variants: int, voice: str, timeout_s: int) -> int:
    """Chế độ T1.12: tạo job công thức, chờ xong, tải và kiểm từng video."""
    print(f"1. Tạo job công thức {recipe} ({variants} phiên bản)")
    inputs = dict(RECIPE_INPUTS, variants=variants, voice=voice)
    names = ("clip-1.mp4", "clip-2.mp4", "clip-3.mp4", "anh-1.png")
    handles = [open(SAMPLES_DIR / n, "rb") for n in names]
    try:
        resp = requests.post(f"{base_url}/api/v1/xvai/jobs", headers=_headers(), timeout=120,
                             data={"recipe_id": recipe, "inputs": json.dumps(inputs, ensure_ascii=False)},
                             files=[("clips", (n, fh)) for n, fh in zip(names, handles)])
    finally:
        for fh in handles:
            fh.close()
    if resp.status_code != 200:
        print(f"KHÔNG ĐẠT: API trả {resp.status_code}: {resp.text[:300]}")
        return 1
    job_id = resp.json()["job_id"]
    print(f"   job_id = {job_id}")

    deadline = time.time() + timeout_s
    while True:
        job = requests.get(f"{base_url}/api/v1/xvai/jobs/{job_id}", headers=_headers(), timeout=30).json()
        stations = job.get("stations", {})
        states = " ".join(f"{k}={v['status']}" for k, v in stations.items())
        print(f"  {states}", flush=True)
        if any(v["status"] == "failed" for v in stations.values()):
            break
        if stations.get("export", {}).get("status") == "done":
            break
        if time.time() > deadline:
            print(f"KHÔNG ĐẠT: job chưa xong sau {timeout_s} giây")
            return 1
        time.sleep(5)

    print("2. Tải video và kiểm")
    out_dir = OUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    probes = {}
    for v in (job.get("data", {}).get("render") or {}).get("videos", []):
        name = v["path"].rsplit("/", 1)[-1]
        try:
            path = download(base_url, f"/api/v1/xvai/jobs/{job_id}/files/{name}", out_dir / name)
        except requests.RequestException:
            continue
        probes[name] = ffprobe(path)
        print(f"   {name}: dựng {v['seconds']} giây bằng {v['encoder']}, lưu ở {path}")
    for name, st in stations.items():
        if st.get("fallback") or st.get("notes"):
            print(f"   trạm {name}: dự phòng={st.get('fallback')} ghi chú={st.get('notes')}")
    result = check_recipe_job(job, probes)
    failed = False
    for name, errs in result.items():
        print(f"   {name}: {'ĐẠT' if not errs else 'KHÔNG ĐẠT: ' + '; '.join(errs)}")
        failed |= bool(errs)
    print("KHÔNG ĐẠT" if failed else "ĐẠT")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--voice", default="vieneu:Trúc Ly")
    parser.add_argument("--script", default=DEFAULT_SCRIPT)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--recipe", help="chạy công thức qua /api/v1/xvai (T1.12) thay luồng cũ")
    parser.add_argument("--variants", type=int, default=3)
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")
    if args.recipe:
        return run_recipe(base_url, args.recipe, args.variants, args.voice, args.timeout)

    print("1. Tải bộ mẫu lên API")
    materials = upload_samples(base_url)
    print("2. Tạo video")
    task_id = create_video(base_url, materials, args.script, args.voice)
    print(f"   task_id = {task_id}")
    task = wait_task(base_url, task_id, args.timeout)
    if task.get("state") != TASK_COMPLETE:
        print(f"KHÔNG ĐẠT: job lỗi ở bước {task.get('failed_stage')}: {task.get('error')}")
        return 1

    print("3. Tải file ra và kiểm")
    out_dir = OUT_DIR / task_id
    out_dir.mkdir(parents=True, exist_ok=True)
    video = download(base_url, task["videos"][0], out_dir / "final-1.mp4")
    audio = download(base_url, task["audio_file"], out_dir / "audio.mp3")
    has_subtitle = bool(task.get("subtitle_path"))
    if has_subtitle:
        download(base_url, task["subtitle_path"], out_dir / "subtitle.srt")
    audio_duration = float(ffprobe(audio)["format"]["duration"])
    errors = check_output(ffprobe(video), audio_duration, has_subtitle)

    print(f"   video: {video}")
    if has_subtitle:
        print(f"   phụ đề: {out_dir / 'subtitle.srt'}")
    if errors:
        print("KHÔNG ĐẠT:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("ĐẠT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
