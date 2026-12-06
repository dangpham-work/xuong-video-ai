from pathlib import Path

import pytest

from app.xvai.pipeline.timeline import load_timeline
from app.xvai.render.command import (
    ENCODER_ARGS,
    MediaInfo,
    build_render_plan,
    escape_filter_path,
    segment_paths,
)

BASE = Path("/job")
WORK = Path("/job/output/.render_v1")
VIDEO = MediaInfo(duration=10.0, width=1920, height=1080, has_audio=True)
SILENT = MediaInfo(duration=10.0, width=1080, height=1920, has_audio=False)
IMAGE = MediaInfo(duration=0.0, width=800, height=800, has_audio=False)


def tl(clips, **extra):
    return load_timeline({"version": 1, "clips": clips, **extra})


def clip(src="a.mp4", start=0.0, end=2.0, **kw):
    return {"src": src, "in": start, "out": end, **kw}


def plan_for(t, media=None, ass=None, encoder="libx264"):
    if media is None:
        media = {}
        for c in t.clips:
            for s in (c.src, c.src_b):
                if s:
                    media[s] = IMAGE if s.endswith(".png") else VIDEO
    return build_render_plan(t, BASE, media, ass, Path("/job/output/v1.mp4"), encoder, WORK)


def graph(args) -> str:
    return args[args.index("-filter_complex") + 1]


def test_all_commands_are_lists_of_str():
    p = plan_for(tl([clip(transition="fade"), clip("b.mp4")]))
    for args in [*p.clip_cmds, *p.transition_cmds, p.final_cmd]:
        assert all(isinstance(x, str) for x in args) and args[0] == "ffmpeg"
    assert p.final_cmd[-1] == "/job/output/v1.mp4"


def test_video_input_uses_trim_window():
    a = plan_for(tl([clip(start=2, end=4.8)])).clip_cmds[0]
    i = a.index("-i")
    # Mở dư 1 s: mép clip do trim cắt, không phụ thuộc cách FFmpeg kết thúc dòng
    # (lệch khung cuối giữa các lần dựng trên CI khi -t cắt đúng mép).
    assert a[i - 4:i] == ["-ss", "2.000", "-t", "3.800"]
    assert a[i + 1] == "/job/a.mp4"


def test_image_input_loops():
    a = plan_for(tl([clip("p.png", 0, 3)])).clip_cmds[0]
    i = a.index("-i")
    assert a[i - 4:i] == ["-loop", "1", "-t", "4.000"]


def test_hostile_filename_is_absolute_path():
    a = plan_for(tl([clip("-x 'y'.mp4")])).clip_cmds[0]
    assert a[a.index("-i") + 1] == "/job/-x 'y'.mp4"


def test_fit_cover_uses_crop_x():
    g = graph(plan_for(tl([clip(fit="cover", crop_x=0.2)])).clip_cmds[0])
    assert "force_original_aspect_ratio=increase" in g and "(iw-1080)*0.2" in g


def test_fit_blur_has_boxblur_and_overlay():
    g = graph(plan_for(tl([clip(fit="blur")])).clip_cmds[0])
    assert "boxblur" in g and "overlay" in g and "force_original_aspect_ratio=decrease" in g


def test_zoom_uses_zoompan():
    assert "zoompan" in graph(plan_for(tl([clip(zoom=0.05)])).clip_cmds[0])


def test_split_layout_uses_vstack_and_second_input():
    a = plan_for(tl([clip(layout="split", src_b="b.mp4", in_b=1, out_b=3)])).clip_cmds[0]
    assert a.count("-i") == 2 and "/job/b.mp4" in a and "vstack" in graph(a)


def test_concat_without_transitions():
    p = plan_for(tl([clip(), clip("b.mp4")]))
    assert p.transition_cmds == []
    bodies = [str(segment_paths(WORK, i)["body"]) for i in range(2)]
    assert p.concat_list.splitlines()[1:] == [f"file '{b}'" for b in bodies]
    assert p.concat_path == WORK / "concat.txt"


def test_xfade_segments_and_order():
    p = plan_for(tl([clip(transition="fade"), clip("b.mp4", transition="fade"), clip("c.mp4")]))
    assert len(p.transition_cmds) == 2
    assert "xfade=transition=fade:duration=0.300:offset=0" in graph(p.transition_cmds[0])
    # thân clip 0 dài 1,7 s, clip giữa 1,4 s (chồng cả hai đầu), clip cuối 1,7 s
    body_t = [a[a.index(str(segment_paths(WORK, i)["body"])) - 1] for i, a in enumerate(p.clip_cmds)]
    assert body_t == ["1.700", "1.400", "1.700"]
    names = [line.rsplit("/", 1)[1].rstrip("'") for line in p.concat_list.splitlines()[1:]]
    assert names == ["c000_body.mp4", "x000.mp4", "c001_body.mp4", "x001.mp4", "c002_body.mp4"]


def test_concat_list_escapes_quotes():
    p = build_render_plan(tl([clip()]), BASE, {"a.mp4": VIDEO}, None, Path("/o.mp4"), "libx264", Path("/t/it's"))
    assert "file '/t/it'\\''s/c000_body.mp4'" in p.concat_list


def test_source_audio_cut_per_clip_into_wav():
    t = tl([clip(transition="fade"), clip("b.mp4")], audio={"source_volume": 0.5})
    p = plan_for(t, {"a.mp4": VIDEO, "b.mp4": SILENT})
    a0, a1 = p.clip_cmds
    # clip 0 có tiếng: cắt tiếng của phần không bị chồng (2,0 − 0,3 s) ra WAV
    assert "[0:a]atrim=duration=1.700" in graph(a0) and str(WORK / "a000.wav") in a0
    # clip 1 câm: đoạn im lặng đúng độ dài
    assert "anullsrc" in graph(a1) and str(WORK / "a001.wav") in a1
    assert p.audio_concat_path == WORK / "audio_concat.txt"
    assert [line.rsplit("/", 1)[1].rstrip("'") for line in p.audio_concat_list.splitlines()[1:]] == [
        "a000.wav", "a001.wav"]


def test_final_reads_source_audio_as_one_input():
    t = tl([clip(), clip("b.mp4"), clip("c.mp4")], audio={"source_volume": 0.5})
    a = plan_for(t).audio_cmd
    assert a.count("-i") == 1 and str(WORK / "audio_concat.txt") in a
    assert "volume=0.500" in graph(a)


def test_no_source_audio_work_when_volume_zero():
    p = plan_for(tl([clip()]))
    assert "a000.wav" not in " ".join(p.clip_cmds[0]) and p.audio_concat_list == ""


def test_ducking_only_with_voice_and_music():
    both = graph(plan_for(tl([clip()], audio={"voice": "v.wav", "music": "m.mp3"})).audio_cmd)
    music_only = graph(plan_for(tl([clip()], audio={"music": "m.mp3"})).audio_cmd)
    off = graph(plan_for(tl([clip()], audio={"voice": "v.wav", "music": "m.mp3", "auto_ducking": False})).audio_cmd)
    assert "sidechaincompress" in both
    assert "sidechaincompress" not in music_only and "sidechaincompress" not in off


def test_music_loops_and_volume():
    a = plan_for(tl([clip()], audio={"music": "m.mp3", "music_volume": 0.2})).audio_cmd
    i = a.index("/job/m.mp3")
    assert a[i - 3:i - 1] == ["-stream_loop", "-1"]
    assert "volume=0.200" in graph(a)


def test_loudnorm_target():
    assert "loudnorm=I=-14" in graph(plan_for(tl([clip()], audio={"voice": "v.wav"})).audio_cmd)


def test_silent_timeline_skips_loudnorm():
    # Không giọng, không nhạc, mọi clip câm: loudnorm trên im lặng tuyệt đối sinh NaN.
    g = graph(plan_for(tl([clip()], audio={"source_volume": 0.5}), {"a.mp4": SILENT}).audio_cmd)
    assert "loudnorm" not in g and "anullsrc" in g


def test_loudnorm_kept_when_any_real_audio():
    assert "loudnorm" in graph(plan_for(tl([clip()], audio={"source_volume": 0.5})).audio_cmd)


def test_final_has_only_video_concat_and_mixed_audio():
    p = plan_for(tl([clip(), clip("b.mp4")], audio={"source_volume": 0.3, "voice": "v.wav", "music": "m.mp3"}))
    a = p.final_cmd
    assert a.count("-i") == 2 and str(WORK / "mix.wav") in a
    assert "[1:a]" not in graph(a) and ["-map", "1:a"] == a[a.index("1:a") - 1:a.index("1:a") + 1]
    assert p.audio_cmd[-1] == str(WORK / "mix.wav") and "pcm_s16le" in p.audio_cmd


def test_silent_audio_cmd_still_writes_mix():
    p = plan_for(tl([clip()]), {"a.mp4": SILENT})
    assert "anullsrc" in graph(p.audio_cmd) and p.audio_cmd[-1] == str(WORK / "mix.wav")


def test_encoder_args_nvenc_only_in_final():
    p = plan_for(tl([clip()]), encoder="h264_nvenc")
    assert "h264_nvenc" in p.final_cmd and "libx264" not in p.final_cmd
    assert "libx264" in p.clip_cmds[0]  # file trung gian luôn dùng libx264


def test_unknown_encoder_rejected():
    with pytest.raises(ValueError):
        plan_for(tl([clip()]), encoder="evil -y")


def test_bitexact_flags_and_duration():
    p = plan_for(tl([clip(), clip("b.mp4")]))
    for args in [*p.clip_cmds, p.final_cmd]:
        for flag in ("+bitexact", "-map_metadata"):
            assert flag in args
    a = p.final_cmd
    assert "+faststart" in a
    assert a[a.index("-t", a.index("-filter_complex")) + 1] == "4.000"
    assert "+bitexact" in p.audio_cmd


def test_decoder_threads_limited():
    a = plan_for(tl([clip()])).clip_cmds[0]
    i = a.index("-ss")
    assert a[i - 2:i] == ["-threads", "2"]


def test_ass_filter_added_and_escaped():
    g = graph(plan_for(tl([clip()]), ass=Path("/job/out:put/it's.ass")).final_cmd)
    assert "ass=" in g and escape_filter_path("/job/out:put/it's.ass") in g


def test_escape_filter_path():
    assert escape_filter_path("/a:b/c'd") == "/a\\\\:b/c\\\\\\'d"


def test_missing_media_info_rejected():
    with pytest.raises(KeyError):
        build_render_plan(tl([clip()]), BASE, {}, None, Path("/o.mp4"), "libx264", WORK)


def test_encoder_table_has_pix_fmt():
    for enc in ("libx264", "h264_nvenc"):
        assert "yuv420p" in ENCODER_ARGS[enc]


def test_final_x264_uses_sliced_threads():
    # x264 chia luồng theo khung (mặc định) cho ra gói tin khác nhau giữa các lần dựng
    # cùng đầu vào trên CI; chia theo lát trong một khung thì tất định (mục 8: cùng md5).
    p = plan_for(tl([clip()]))
    i = p.final_cmd.index("-x264-params")
    assert "sliced-threads=1" in p.final_cmd[i + 1].split(":")


def test_mix_uses_amerge_pan_not_amix():
    # amix 3 đầu vào cho kết quả phụ thuộc thứ tự dữ liệu tới (dựng hai lần lệch md5).
    t = tl([clip()], audio={"source_volume": 0.2, "voice": "v.wav", "music": "m.mp3"})
    g = graph(plan_for(t).audio_cmd)
    assert "amix=" not in g
    assert "amerge=inputs=3,pan=stereo|c0=c0+c2+c4|c1=c1+c3+c5" in g


def test_mix_two_inputs():
    g = graph(plan_for(tl([clip()], audio={"voice": "v.wav", "music": "m.mp3", "auto_ducking": False})).audio_cmd)
    assert "amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3" in g
