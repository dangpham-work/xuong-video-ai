"""Cờ bắt buộc gắn nhãn AI.

Đăng chốt ngày 05/12/2026 (bối-cảnh.md, dòng 6): video có avatar, nhép môi, giọng
nhân bản hoặc cảnh do AI sinh thì nhãn AI luôn bật, người dùng không tắt được.
"""

from __future__ import annotations

from app.xvai.pipeline.context import JobContext


def force_ai_label(ctx: JobContext, reason: str) -> None:
    block = ctx.data.setdefault("ai_flags", {"reasons": []})
    if reason not in block["reasons"]:
        block["reasons"].append(reason)


def ai_label_on(ctx: JobContext, requested: object) -> bool:
    return bool(requested) or bool((ctx.data.get("ai_flags") or {}).get("reasons"))
