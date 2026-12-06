"""Mẫu dựng bán hàng (`config/xvai/mau_dung/<id>.yaml`): thông số cho `plan_sales`."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.xvai.pipeline.timeline import Canvas, Transition

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "config" / "xvai" / "mau_dung"
_ID = re.compile(r"^[a-z0-9_]+$")


class TemplateError(ValueError):
    """Mẫu dựng không có hoặc sai."""


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HookSpec(_M):
    max_seconds: Annotated[float, Field(gt=0.5, le=3.0)] = 3.0
    style: Literal["hook"] = "hook"
    pick: Literal["highest_score"] = "highest_score"


class BodySpec(_M):
    fit: Literal["cover", "blur"] = "cover"
    zoom: Annotated[float, Field(ge=0, le=0.2)] = 0.0
    transition: Transition = "none"
    max_shot: Annotated[float, Field(ge=1.0, le=6.0)] = 3.0
    order: Literal["shuffle", "as_is"] = "shuffle"


class PriceSpec(_M):
    show: bool = True
    at: Literal["after_hook", "before_cta"] = "after_hook"
    seconds: Annotated[float, Field(gt=0, le=10)] = 2.5


class CtaSpec(_M):
    style: Literal["cta"] = "cta"
    min_seconds: Annotated[float, Field(ge=0, le=5)] = 1.5


class Extras(_M):
    numbered: bool = False
    countdown: bool = False
    split_compare: bool = False


class AudioSpec(_M):
    source_volume: Annotated[float, Field(ge=0, le=1)] = 0.0
    music_volume: Annotated[float, Field(ge=0, le=1)] = 0.15


class SalesTemplate(_M):
    id: str
    title_vi: str
    canvas: Canvas = Field(default_factory=Canvas)
    hook: HookSpec = Field(default_factory=HookSpec)
    body: BodySpec = Field(default_factory=BodySpec)
    price: PriceSpec = Field(default_factory=PriceSpec)
    cta: CtaSpec = Field(default_factory=CtaSpec)
    extras: Extras = Field(default_factory=Extras)
    audio: AudioSpec = Field(default_factory=AudioSpec)


def list_templates() -> list[str]:
    return sorted(p.stem for p in TEMPLATES_DIR.glob("*.yaml"))


def load_template(template_id: str) -> SalesTemplate:
    if not _ID.match(template_id or ""):
        raise TemplateError(f"Tên mẫu dựng không hợp lệ: {template_id!r}")
    path = TEMPLATES_DIR / f"{template_id}.yaml"
    if not path.is_file():
        raise TemplateError(f"Không có mẫu «{template_id}». Có: {', '.join(list_templates())}")
    try:
        tpl = SalesTemplate.model_validate(yaml.safe_load(path.read_text("utf-8")))
    except ValidationError as err:
        raise TemplateError(f"Mẫu «{template_id}» sai: {err}") from None
    if tpl.id != template_id:
        raise TemplateError(f"Mẫu «{template_id}» ghi id khác tên file: {tpl.id}")
    return tpl
