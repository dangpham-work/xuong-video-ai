"""Dựng các lệnh FFmpeg (danh sách tham số) từ Timeline. Hàm thuần, không chạy gì.

Bộ dựng chạy theo bước để bộ nhớ không tăng theo số clip (một lệnh duy nhất đọc
song song mọi clip, khung hình của clip sau xếp hàng trong RAM: 10 clip 1080p
tốn khoảng 3 GB):

1. Mỗi clip một lệnh: cắt đoạn → co giãn, cắt khung → phóng nhẹ, xuất tối đa ba
   đoạn: đầu (chồng với chuyển cảnh trước), thân, đuôi (chồng với chuyển cảnh sau).
2. Mỗi chuyển cảnh một lệnh: `xfade` giữa đuôi clip trước và đầu clip sau.
3. Lệnh cuối: đọc lần lượt thân và chuyển cảnh (concat demuxer), chèn phụ đề ASS,
   trộn tiếng gốc, giọng, nhạc (nén nhạc khi có giọng), chuẩn hóa -14 LUFS,
   xuất H.264/AAC.

Bộ dựng không quyết định nghiệp vụ: mọi thông số lấy từ Timeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.xvai.pipeline.timeline import MEDIA_IMAGE_EXT, Clip, Timeline, timeline_duration

FONTS_DIR = Path(__file__).resolve().parents[3] / "resource" / "fonts"

ENCODER_ARGS: dict[str, list[str]] = {
    # sliced-threads: luồng chia theo lát trong một khung. Chia theo khung (mặc định) cho
    # gói tin khác nhau giữa các lần dựng cùng đầu vào trên CI; lát chỉ chậm hơn ~8%.
    "libx264": ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-x264-params", "sliced-threads=1"],
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "21", "-pix_fmt", "yuv420p"],
}
# File trung gian: nhanh, gần như không mất chất lượng, cùng thông số để nối được.
INTERMEDIATE_ARGS = [
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p", "-threads", "2",
]
BITEXACT = ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact"]
DECODE_THREADS = ["-threads", "2"]
_AUDIO_FMT = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"


@dataclass
class MediaInfo:
    duration: float
    width: int
    height: int
    has_audio: bool
    rotation: int = 0


@dataclass
class RenderPlan:
    clip_cmds: list[list[str]] = field(default_factory=list)
    transition_cmds: list[list[str]] = field(default_factory=list)
    concat_list: str = ""
    concat_path: Path | None = None
    audio_concat_list: str = ""
    audio_concat_path: Path | None = None
    audio_cmd: list[str] = field(default_factory=list)
    final_cmd: list[str] = field(default_factory=list)


def _even(x: float) -> int:
    """Làm tròn về số chẵn gần nhất (bộ mã hóa yuv420p cần cạnh chẵn), tối thiểu 2."""
    return max(2, 2 * round(x / 2))


def _f(x: float) -> str:
    return f"{x:.3f}"


def escape_filter_path(path: str) -> str:
    """Thoát đường dẫn cho giá trị tùy chọn nằm trong filtergraph (hai lớp)."""
    level1 = path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return "".join("\\" + ch if ch in "\\'[],;" else ch for ch in level1)


def _concat_line(path: Path) -> str:
    return "file '" + str(path).replace("'", "'\\''") + "'"


def _is_image(src: str) -> bool:
    return Path(src).suffix.lower() in MEDIA_IMAGE_EXT


# Mở nguồn dư ra INPUT_SLACK giây; trim trong chuỗi lọc cắt đúng độ dài clip. Nếu -t
# cắt đúng mép, vài khung cuối phụ thuộc cách FFmpeg 8 (CLI đa luồng) chốt mốc kết
# thúc dòng cho bộ lọc fps, nên lệch giữa các lần dựng (thấy trên CI: 8 khung cuối).
INPUT_SLACK = 1.0


def _media_input(path: Path, start: float, duration: float, fps: int) -> list[str]:
    window = _f(duration + INPUT_SLACK)
    if _is_image(path.name):
        return ["-framerate", str(fps), "-loop", "1", "-t", window, "-i", str(path)]
    return [*DECODE_THREADS, "-ss", _f(start), "-t", window, "-i", str(path)]


def _fit_chain(src_label: str, out_label: str, clip: Clip, w: int, h: int, fps: int, tag: str) -> str:
    """Chuỗi lọc đưa một nguồn về khung w×h, đúng độ dài clip."""
    tail = (
        # tpad: nguồn ngắn hơn clip thì giữ khung cuối, đoạn luôn đủ độ dài.
        f"setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration={_f(clip.duration)},"
        f"trim=duration={_f(clip.duration)},"
        f"setpts=PTS-STARTPTS,settb=AVTB"
    )
    zoom = ""
    if clip.zoom > 0:
        frames = max(1, round(clip.duration * fps))
        zoom = (
            f"zoompan=z='1+{clip.zoom:g}*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={w}x{h}:fps={fps},"
        )
    if clip.fit == "blur":
        return (
            f"[{src_label}]fps={fps},split=2[bg{tag}][fg{tag}];"
            f"[bg{tag}]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:2[bgb{tag}];"
            f"[fg{tag}]scale={w}:{h}:force_original_aspect_ratio=decrease[fgs{tag}];"
            f"[bgb{tag}][fgs{tag}]overlay=(W-w)/2:(H-h)/2,{zoom}{tail}[{out_label}]"
        )
    return (
        f"[{src_label}]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h}:(iw-{w})*{clip.crop_x:g}:(ih-{h})/2,{zoom}{tail}[{out_label}]"
    )


def _overlaps(t: Timeline) -> list[tuple[float, float]]:
    """(phần đầu, phần đuôi) của mỗi clip bị chuyển cảnh chồng lên."""
    n = len(t.clips)
    result = []
    for i, clip in enumerate(t.clips):
        before = t.clips[i - 1] if i > 0 else None
        head = before.transition_duration if before and before.transition != "none" else 0.0
        tail = clip.transition_duration if i < n - 1 and clip.transition != "none" else 0.0
        result.append((head, tail))
    return result


def segment_paths(work_dir: Path, i: int) -> dict[str, Path]:
    return {part: work_dir / f"c{i:03d}_{part}.mp4" for part in ("head", "body", "tail")}


def audio_segment_path(work_dir: Path, i: int) -> Path:
    return work_dir / f"a{i:03d}.wav"


def _clip_cmd(
    t: Timeline, i: int, base: Path, work_dir: Path, head: float, tail: float, ffmpeg_bin: str,
    source_audio: bool | None,
) -> list[str]:
    """`source_audio`: None = không cần tiếng gốc; True/False = clip có/không có tiếng."""
    clip = t.clips[i]
    w, h, fps = t.canvas.width, t.canvas.height, t.canvas.fps
    args = [ffmpeg_bin, "-hide_banner", "-nostdin", "-loglevel", "error", "-y"]
    args += _media_input(base / clip.src, clip.in_, clip.duration, fps)
    graph: list[str] = []
    if clip.layout == "split":
        args += _media_input(base / clip.src_b, clip.in_b, clip.duration, fps)
        half = h // 2
        graph.append(_fit_chain("0:v", "top", clip, w, half, fps, "t"))
        graph.append(_fit_chain("1:v", "bot", clip, w, h - half, fps, "b"))
        graph.append("[top][bot]vstack=inputs=2[fit]")
    else:
        graph.append(_fit_chain("0:v", "fit", clip, w, h, fps, "m"))

    body_end = clip.duration - tail
    parts = [("body", head, body_end)]
    if head > 0:
        parts.insert(0, ("head", 0.0, head))
    if tail > 0:
        parts.append(("tail", body_end, clip.duration))
    paths = segment_paths(work_dir, i)
    if len(parts) == 1:
        graph.append(f"[fit]trim=start={_f(head)}:end={_f(body_end)},setpts=PTS-STARTPTS[body]")
    else:
        labels = "".join(f"[s{k}]" for k in range(len(parts)))
        graph.append(f"[fit]split={len(parts)}{labels}")
        for k, (name, start, end) in enumerate(parts):
            graph.append(f"[s{k}]trim=start={_f(start)}:end={_f(end)},setpts=PTS-STARTPTS[{name}]")
    if source_audio is not None:
        # Tiếng gốc của phần không bị chồng với chuyển cảnh sau, ghi WAV để nối chính xác.
        seg = _f(clip.duration - tail)
        if source_audio:
            graph.append(f"[0:a]atrim=duration={seg},asetpts=PTS-STARTPTS,{_AUDIO_FMT},apad=whole_dur={seg}[aud]")
        else:
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={seg},{_AUDIO_FMT}[aud]")
    args += ["-filter_complex", ";".join(graph)]
    for name, start, end in parts:
        args += ["-map", f"[{name}]", *INTERMEDIATE_ARGS, "-r", str(fps), "-an", *BITEXACT,
                 "-t", _f(end - start), str(paths[name])]
    if source_audio is not None:
        args += ["-map", "[aud]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-vn", *BITEXACT,
                 "-t", seg, str(audio_segment_path(work_dir, i))]
    return args


def _transition_cmd(t: Timeline, i: int, work_dir: Path, ffmpeg_bin: str) -> list[str]:
    clip = t.clips[i]
    td = clip.transition_duration
    out = work_dir / f"x{i:03d}.mp4"
    return [
        ffmpeg_bin, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-i", str(segment_paths(work_dir, i)["tail"]),
        "-i", str(segment_paths(work_dir, i + 1)["head"]),
        "-filter_complex",
        f"[0:v]settb=AVTB[a];[1:v]settb=AVTB[b];"
        f"[a][b]xfade=transition={clip.transition}:duration={_f(td)}:offset=0,format=yuv420p[x]",
        "-map", "[x]", *INTERMEDIATE_ARGS, "-r", str(t.canvas.fps), "-an", *BITEXACT,
        "-t", _f(td), str(out),
    ]


def build_render_plan(
    t: Timeline,
    base_dir: Path,
    media: dict[str, MediaInfo],
    ass_path: Path | None,
    out_path: Path,
    encoder: str,
    work_dir: Path,
    ffmpeg_bin: str = "ffmpeg",
) -> RenderPlan:
    if encoder not in ENCODER_ARGS:
        raise ValueError(f"Bộ mã hóa không hỗ trợ: {encoder!r}")
    missing = [s for c in t.clips for s in (c.src, c.src_b) if s is not None and s not in media]
    if missing:
        raise KeyError(f"Thiếu thông tin nguồn (ffprobe) cho: {', '.join(missing)}")
    base, work_dir = Path(base_dir), Path(work_dir)
    n = len(t.clips)
    total = timeline_duration(t)
    overlaps = _overlaps(t)
    plan = RenderPlan()

    real_source = any(media[c.src].has_audio and not _is_image(c.src) for c in t.clips)
    use_source = t.audio.source_volume > 0 and real_source

    # Bước 1 và 2: từng clip, từng chuyển cảnh.
    order: list[Path] = []
    for i in range(n):
        head, tail = overlaps[i]
        clip = t.clips[i]
        has_audio = media[clip.src].has_audio and not _is_image(clip.src)
        plan.clip_cmds.append(
            _clip_cmd(t, i, base, work_dir, head, tail, ffmpeg_bin, has_audio if use_source else None)
        )
        order.append(segment_paths(work_dir, i)["body"])
        if tail > 0:
            plan.transition_cmds.append(_transition_cmd(t, i, work_dir, ffmpeg_bin))
            order.append(work_dir / f"x{i:03d}.mp4")
    plan.concat_path = work_dir / "concat.txt"
    plan.concat_list = "ffconcat version 1.0\n" + "\n".join(_concat_line(p) for p in order) + "\n"
    if use_source:
        plan.audio_concat_path = work_dir / "audio_concat.txt"
        plan.audio_concat_list = "ffconcat version 1.0\n" + "\n".join(
            _concat_line(audio_segment_path(work_dir, i)) for i in range(n)
        ) + "\n"

    # Bước 3: trộn tiếng ra mix.wav (lệnh riêng, không dính lịch đọc của hình).
    mix_path = work_dir / "mix.wav"
    inputs: list[str] = []
    count = 0
    graph: list[str] = []
    mix: list[str] = []
    if use_source:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(plan.audio_concat_path)]
        graph.append(f"[{count}:a]{_AUDIO_FMT},volume={t.audio.source_volume:.3f}[src]")
        count += 1
        mix.append("[src]")

    voice_label = None
    if t.audio.voice:
        inputs += ["-i", str(base / t.audio.voice)]
        graph.append(f"[{count}:a]{_AUDIO_FMT}[voice]")
        count += 1
        voice_label = "voice"

    if t.audio.music:
        inputs += ["-stream_loop", "-1", "-i", str(base / t.audio.music)]
        graph.append(
            f"[{count}:a]atrim=duration={_f(total)},asetpts=PTS-STARTPTS,{_AUDIO_FMT},"
            f"volume={t.audio.music_volume:.3f}[music]"
        )
        count += 1
        if voice_label and t.audio.auto_ducking:
            graph.append("[voice]asplit=2[voicemix][voicesc]")
            graph.append("[music][voicesc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[musicd]")
            voice_label = "voicemix"
            mix.append("[musicd]")
        else:
            mix.append("[music]")
    if voice_label:
        mix.append(f"[{voice_label}]")

    if not mix:
        # Im lặng tuyệt đối: loudnorm chia cho độ to bằng 0 sinh NaN, nên bỏ qua.
        graph.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={_f(total)},{_AUDIO_FMT}[aout]")
    else:
        if len(mix) == 1:
            graph.append(f"{mix[0]}anull[amix]")
        else:
            # Cộng từng mẫu bằng amerge + pan; amix nhiều đầu vào cho kết quả phụ thuộc
            # thứ tự dữ liệu tới nên dựng hai lần có thể lệch md5.
            padded = "".join(f"{label}apad[m{k}];" for k, label in enumerate(mix))
            left = "+".join(f"c{2 * k}" for k in range(len(mix)))
            right = "+".join(f"c{2 * k + 1}" for k in range(len(mix)))
            joined = "".join(f"[m{k}]" for k in range(len(mix)))
            graph.append(
                f"{padded}{joined}amerge=inputs={len(mix)},pan=stereo|c0={left}|c1={right}[amix]"
            )
        graph.append(
            f"[amix]apad,atrim=duration={_f(total)},"
            f"loudnorm=I={t.audio.loudness_lufs:g}:TP=-1.5:LRA=11,{_AUDIO_FMT}[aout]"
        )

    plan.audio_cmd = [
        ffmpeg_bin, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        *inputs,
        "-filter_complex", ";".join(graph),
        "-map", "[aout]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
        "-t", _f(total), *BITEXACT, str(mix_path),
    ]

    # Bước 4: lệnh cuối, chỉ ghép hình, đặt logo shop, chèn phụ đề, gắn tiếng đã trộn.
    logo_inputs: list[str] = []
    video = "[0:v]"
    vparts: list[str] = []
    brand = t.brand
    if brand is not None and brand.logo is not None:
        box = brand.logo_box
        w, h = t.canvas.width, t.canvas.height
        logo_inputs = ["-i", str(base / brand.logo)]
        vparts.append(
            f"[2:v]scale={_even(w * box.width)}:{_even(h * box.height)}:force_original_aspect_ratio=decrease,"
            f"format=rgba[logo]"
        )
        vparts.append(f"{video}[logo]overlay=x={round(w * box.x)}:y={round(h * box.y)}:eof_action=repeat[vlogo]")
        video = "[vlogo]"
    if ass_path is not None:
        vparts.append(
            f"{video}ass=filename={escape_filter_path(str(ass_path))}"
            f":fontsdir={escape_filter_path(str(FONTS_DIR))}[vout]"
        )
    else:
        vparts.append(f"{video}null[vout]")
    vgraph = ";".join(vparts)
    plan.final_cmd = [
        ffmpeg_bin, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(plan.concat_path),
        "-i", str(mix_path),
        *logo_inputs,
        "-filter_complex", vgraph,
        "-map", "[vout]", "-map", "1:a",
        *ENCODER_ARGS[encoder], "-threads", "4",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-r", str(t.canvas.fps), "-t", _f(total),
        "-movflags", "+faststart", *BITEXACT,
        # M8: nhãn AI do trạm lập kế hoạch ghi trong Timeline; bộ dựng chỉ chép sang file.
        *(["-metadata", f"comment={t.metadata['ai_disclosure']}"] if t.metadata.get("ai_disclosure") else []),
        str(out_path),
    ]
    return plan
