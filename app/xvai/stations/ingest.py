"""Trạm `ingest` (M1): nhận file tải lên (và link, Task 5.2), kiểm, chuẩn hóa.

- Đuôi file phải nằm trong `config/xvai/ingest.yaml` và nội dung phải khớp chữ
  ký (magic bytes) của đuôi đó: file `.mp4` chứa HTML bị từ chối.
- File được chép vào `workspace_temp/ingest/` với tên an toàn `src_XX.<đuôi>`;
  tên gốc giữ trong `original_name`. Nhờ vậy tên file của người dùng không bao
  giờ đi vào lệnh FFmpeg.
- Video không phải H.264/AAC, không đúng 30 fps, hoặc có xoay thì chuẩn hóa về
  MP4 H.264/AAC 30 fps (áp xoay vào điểm ảnh).
"""

from __future__ import annotations

import ipaddress
import shutil
import socket
import time
import subprocess
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import yaml
from loguru import logger

from app.xvai.pipeline.context import JobContext, UnsafePathError
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.render.probe import ProbeError, probe_streams

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "ingest.yaml"
IMAGE_KINDS = {"jpeg", "png", "webp"}


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def sniff_kind(path: Path) -> str | None:
    with open(path, "rb") as fh:
        head = fh.read(32)
    if head[4:8] == b"ftyp":
        return "ftyp"
    if head.startswith(b"\x1aE\xdf\xa3"):
        return "ebml"
    if head.startswith(b"RIFF") and head[8:12] == b"AVI ":
        return "avi"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    return None


class UnsafeLinkError(ValueError):
    """Link không phải http(s) công khai."""


def _resolve_host(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def check_link(url: str) -> str:
    """Chỉ nhận http(s) tới địa chỉ công khai (chặn SSRF vào máy nội bộ)."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UnsafeLinkError(f"Link phải bắt đầu bằng http:// hoặc https://: {url!r}")
    host = parsed.hostname.lower().rstrip(".")
    allowed = load_config().get("allowed_hosts") or []
    if not any(host == d or host.endswith("." + d) for d in allowed):
        raise UnsafeLinkError(f"Link từ {host} chưa hỗ trợ (nhận: {', '.join(allowed)})")
    try:
        addresses = _resolve_host(parsed.hostname)
    except (socket.gaierror, UnicodeError):
        raise UnsafeLinkError(f"Không phân giải được tên miền: {parsed.hostname}") from None
    for addr in addresses:
        ip = ipaddress.ip_address(addr.split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise UnsafeLinkError(f"Link trỏ tới địa chỉ nội bộ: {parsed.hostname}")
    return url


def download_link(url: str, dest_dir: Path, conf: dict) -> Path:
    """Tải một link bằng thư viện yt-dlp (không gọi lệnh). Thiếu gói thì ImportError."""
    import yt_dlp

    dest_dir.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + float(conf["download_timeout"])

    def stop_when_late(_status: dict) -> None:
        # socket_timeout chỉ chặn từng lần đọc; máy chủ nhả dữ liệu nhỏ giọt thì
        # cần hạn tổng. Ném lỗi trong hook thì yt-dlp dừng tải.
        if time.monotonic() > deadline:
            raise RuntimeError(f"Tải link quá {conf['download_timeout']} giây")

    opts = {
        "allowed_extractors": list(conf["allowed_extractors"]),
        "progress_hooks": [stop_when_late],
        "format": "bv*[height<=1920]+ba/b[height<=1920]/b",
        "merge_output_format": "mp4",
        "outtmpl": str(dest_dir / "link_%(autonumber)02d.%(ext)s"),
        "noplaylist": True,
        "max_filesize": conf["max_bytes"],
        "socket_timeout": 30,
        "restrictfilenames": True,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    downloads = (info or {}).get("requested_downloads") or []
    if not downloads or not Path(downloads[0]["filepath"]).is_file():
        raise RuntimeError("yt-dlp không trả về file")
    return Path(downloads[0]["filepath"])


def safe_name(i: int, ext: str) -> str:
    return f"src_{i:02d}.{ext.lower()}"


def _needs_normalize(info: dict, target_fps: int) -> bool:
    return (
        info["video_codec"] != "h264"
        or (info["has_audio"] and info["audio_codec"] != "aac")
        or abs(info["fps"] - target_fps) > 0.01
        or info["rotation"] != 0
        or info["container_ext"] != "mp4"
        or info["pix_fmt"] != "yuv420p"
    )


def normalize_video(src: Path, dst: Path, target_fps: int, timeout: int) -> Path:
    """Chuyển về MP4 H.264/AAC CFR; FFmpeg tự áp xoay khi mã hóa lại."""
    args = [
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-i", str(src),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", f"fps={target_fps},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", "-metadata:s:v:0", "rotate=0",
        str(dst),
    ]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise StationError(f"Không chuẩn hóa được video {src.name}: {proc.stderr.strip()[-300:]}")
    return dst


def _as_list(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    return [str(v) for v in value if str(v).strip()]


def _accept_file(
    ctx: JobContext, src: Path, index: int, conf: dict, rejected: list,
    source: str = "file", original_name: str | None = None,
) -> dict | None:
    name = original_name or src.name
    ext = src.suffix.lower().lstrip(".")
    if not src.is_file():
        rejected.append({"name": name, "reason_vi": "Không tìm thấy file"})
        return None
    if ext not in conf["allowed"]:
        rejected.append({"name": name, "reason_vi": f"Không nhận đuôi .{ext or '(trống)'}"})
        return None
    if src.stat().st_size > conf["max_bytes"]:
        limit_mb = conf["max_bytes"] // (1024 * 1024)
        rejected.append({"name": name, "reason_vi": f"Vượt dung lượng cho phép ({limit_mb} MB)"})
        return None
    kind = sniff_kind(src)
    if kind != conf["allowed"][ext]:
        rejected.append({"name": name, "reason_vi": f"Nội dung không phải file .{ext} thật"})
        return None

    work = ctx.temp_dir("ingest")
    dst = work / safe_name(index, ext)
    shutil.copyfile(src, dst)
    try:
        info = probe_streams(dst, timeout=conf["probe_timeout"])
    except ProbeError:
        rejected.append({"name": name, "reason_vi": "File hỏng hoặc không đọc được"})
        dst.unlink(missing_ok=True)
        return None

    is_image = kind in IMAGE_KINDS
    if not is_image and _needs_normalize(info | {"container_ext": ext}, conf["target_fps"]):
        norm = work / f"norm_{index:02d}.mp4"
        # Video dài trên máy ít nhân cần lâu hơn mức cố định: cho gấp đôi thời lượng video.
        timeout = max(conf["normalize_timeout"], 2 * float(info.get("duration") or 0))
        normalize_video(dst, norm, conf["target_fps"], timeout)
        dst.unlink(missing_ok=True)
        dst = norm
        info = probe_streams(dst, timeout=conf["probe_timeout"])
    return {
        "path": ctx.relpath(dst),
        "kind": "image" if is_image else "video",
        "duration": 0.0 if is_image else round(info["duration"], 3),
        "width": info["width"],
        "height": info["height"],
        "fps": 0.0 if is_image else round(info["fps"], 3),
        "has_audio": False if is_image else info["has_audio"],
        "source": source,
        "original_name": name,
    }


def _inside_job(ctx: JobContext, path: str) -> Path | None:
    """Chỉ nhận file nằm trong thư mục job (API và CLI chép file vào `uploads/` trước).
    Đường dẫn ra ngoài job (tuyệt đối, `..`, symlink) bị từ chối."""
    try:
        raw = Path(path)
        if raw.is_absolute():
            return ctx.resolve(ctx.relpath(raw))
        return ctx.resolve(path)
    except UnsafePathError:
        return None


def run_ingest(ctx: JobContext, params: dict) -> StationResult:
    conf = load_config()
    files = _as_list(params.get("files"))
    links = _as_list(params.get("links"))
    media: list[dict] = []
    rejected: list[dict] = []
    notes: list[str] = []
    fallback = None

    for path in files:
        src = _inside_job(ctx, path)
        if src is None:
            rejected.append({"name": Path(path).name, "reason_vi": "Đường dẫn không hợp lệ"})
            continue
        item = _accept_file(ctx, src, len(media) + len(rejected), conf, rejected)
        if item:
            media.append(item)

    if links:
        link_media, link_notes, link_fallback = _ingest_links(ctx, links, conf, start=len(media) + len(rejected))
        media += link_media
        notes += link_notes
        fallback = link_fallback

    for item in rejected:
        notes.append(f"Bỏ «{item['name']}»: {item['reason_vi']}")
    limit = params.get("max_duration")
    if limit:
        length = sum(m["duration"] for m in media)
        if length > float(limit) + 1:
            raise StationError(f"Video dài {length:.0f} giây, hơn mức {float(limit):.0f} giây đã chọn")
    ctx.data["ingest"] = {"media": media, "rejected": rejected}
    logger.bind(job_id=ctx.job_id, station="ingest").info(
        "nhận {} nguồn, bỏ {}", len(media), len(rejected)
    )
    if not media:
        raise StationError("Không có clip hay ảnh nào dùng được")
    return StationResult(fallback=fallback, notes=notes)


def _ingest_links(ctx: JobContext, links: list[str], conf: dict, start: int):
    """Tải từng link; link lỗi thì bỏ kèm ghi chú, không làm hỏng cả job."""
    if len(links) > conf["max_links"]:
        raise StationError(f"Chỉ nhận tối đa {conf['max_links']} link mỗi lần")
    media: list[dict] = []
    notes: list[str] = []
    rejected: list[dict] = []
    for offset, url in enumerate(links):
        try:
            url = check_link(url)
        except UnsafeLinkError as err:
            notes.append(f"Bỏ link: {err}")
            continue
        try:
            path = download_link(url, ctx.temp_dir("ingest") / f"link_{offset:02d}", conf)
        except ImportError:
            notes.append(f"Máy chủ chưa cài yt-dlp nên bỏ {len(links)} link")
            return media, notes, "khong_tai_link"
        except Exception as err:  # yt-dlp ném nhiều loại lỗi khác nhau
            notes.append(f"Không tải được {url}: {str(err)[:200]}")
            continue
        item = _accept_file(ctx, path, start + offset, conf, rejected, source="link", original_name=url)
        if item:
            media.append(item)
    for item in rejected:
        notes.append(f"Bỏ link «{item['name']}»: {item['reason_vi']}")
    return media, notes, None


station("ingest")(run_ingest)
