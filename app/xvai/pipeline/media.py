"""Danh sách nguồn hiện hành cho các trạm sau ingest."""

from __future__ import annotations

from app.xvai.pipeline.context import JobContext

# Trạm sửa nguồn, mới nhất trước.
MEDIA_STATIONS = ("motion", "studio", "silence_cut", "ingest")


def current_media(ctx: JobContext) -> list[dict]:
    for name in MEDIA_STATIONS:
        block = ctx.data.get(name)
        if block and "media" in block:
            return block["media"]
    return []
