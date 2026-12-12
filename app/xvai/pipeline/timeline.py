"""Hợp đồng Timeline JSON (phiên bản 1) giữa trạm lập kế hoạch và bộ dựng.

Theo đề bài (`docs/xvai/đề-bài.md`, mục "Timeline JSON"), thêm: `version`,
`clips[].transition_duration`, `clips[].layout` (+ `src_b`, `in_b`, `out_b`),
`audio.loudness_lufs` và `brand` (T4.3, không bắt buộc). File JSON Schema ở `SCHEMA_PATH` sinh từ các model
này bằng `scripts/xvai/export_timeline_schema.py`; test giữ hai bên khớp nhau.
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

from pydantic import (
    StringConstraints,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from app.xvai.vi_text import to_nfc

SCHEMA_PATH = (
    Path(__file__).resolve().parents[3] / "config" / "xvai" / "schemas" / "timeline.v1.schema.json"
)
MEDIA_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}

Fit = Literal["cover", "blur", "crop"]
Transition = Literal["none", "fade", "slideleft", "wipeleft"]
Style = Literal["hook", "title", "caption", "price", "cta", "label"]
Seconds = Annotated[float, Field(ge=0)]
Unit = Annotated[float, Field(ge=0, le=1)]


class TimelineError(ValueError):
    """Timeline không hợp lệ; thông báo có đường dẫn tới trường lỗi."""


def _check_rel_path(value: str) -> str:
    path = PurePosixPath(value.replace("\\", "/"))
    if not value or path.is_absolute() or ".." in path.parts or value.startswith("~"):
        raise ValueError("đường dẫn phải tương đối với thư mục job, không chứa '..'")
    return value


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Canvas(_Model):
    width: Annotated[int, Field(ge=240, le=3840, multiple_of=2)] = 1080
    height: Annotated[int, Field(ge=240, le=3840, multiple_of=2)] = 1920
    fps: Literal[24, 25, 30, 60] = 30


class Clip(_Model):
    src: str
    in_: Seconds = Field(alias="in")
    out: Seconds
    fit: Fit = "cover"
    crop_x: Unit = 0.5
    zoom: Annotated[float, Field(ge=0, le=0.2)] = 0.0
    transition: Transition = "none"
    transition_duration: Annotated[float, Field(ge=0.1, le=1.0)] = 0.3
    layout: Literal["full", "split"] = "full"
    src_b: str | None = None
    in_b: Seconds | None = None
    out_b: Seconds | None = None

    _src = field_validator("src", "src_b")(lambda v: v if v is None else _check_rel_path(v))

    @model_validator(mode="after")
    def _check(self) -> Clip:
        if self.out <= self.in_:
            raise ValueError("out phải lớn hơn in")
        if self.layout == "split":
            if self.src_b is None or self.in_b is None or self.out_b is None:
                raise ValueError("layout 'split' cần src_b, in_b, out_b")
            if abs((self.out_b - self.in_b) - (self.out - self.in_)) > 1e-6:
                raise ValueError("out_b - in_b phải bằng out - in")
        return self

    @property
    def duration(self) -> float:
        return self.out - self.in_


class AudioMix(_Model):
    voice: str | None = None
    music: str | None = None
    source_volume: Unit = 0.0
    music_volume: Unit = 0.15
    auto_ducking: bool = True
    loudness_lufs: Annotated[float, Field(ge=-30, le=-5)] = -14

    _paths = field_validator("voice", "music")(lambda v: v if v is None else _check_rel_path(v))


class Word(_Model):
    w: str
    start: Seconds
    end: Seconds

    _nfc = field_validator("w")(lambda v: to_nfc(v))


class TextItem(_Model):
    text: str
    start: Seconds
    end: Seconds
    style: Style
    words: list[Word] | None = None

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = to_nfc(v).strip()
        if not v:
            raise ValueError("text không được rỗng")
        return v

    @model_validator(mode="after")
    def _check(self) -> TextItem:
        if self.end <= self.start:
            raise ValueError("end phải lớn hơn start")
        if self.words is not None:
            if self.style != "caption":
                raise ValueError("words chỉ dùng cho style 'caption'")
            for word in self.words:
                if word.end < word.start or word.start < self.start - 1e-6 or word.end > self.end + 1e-6:
                    raise ValueError(f"words: từ {word.w!r} nằm ngoài khoảng của dòng")
        return self


HexColor = Annotated[str, Field(pattern=r"^#[0-9A-F]{6}$")]


class LogoBox(_Model):
    """Hộp đặt logo, tính theo tỉ lệ khung; logo co vừa hộp, giữ tỉ lệ."""

    x: Unit
    y: Unit
    width: Annotated[float, Field(gt=0, le=1)]
    height: Annotated[float, Field(gt=0, le=1)]

    @model_validator(mode="after")
    def _inside(self) -> LogoBox:
        if self.x + self.width > 1 + 1e-6 or self.y + self.height > 1 + 1e-6:
            raise ValueError("hộp logo phải nằm trong khung")
        return self


class Brand(_Model):
    """Nhận diện shop (T4.3): logo và màu hộp chữ của câu kêu gọi, giá."""

    logo: str | None = None
    logo_box: LogoBox | None = None
    accent: HexColor | None = None
    accent_text: HexColor | None = None
    font: Annotated[str, StringConstraints(max_length=64, pattern=r"^[\w ]+$")] | None = None  # T6.9

    _logo = field_validator("logo")(lambda v: v if v is None else _check_rel_path(v))

    @model_validator(mode="after")
    def _pairs(self) -> Brand:
        if (self.logo is None) != (self.logo_box is None):
            raise ValueError("logo và logo_box phải đi cùng nhau")
        if (self.accent is None) != (self.accent_text is None):
            raise ValueError("accent và accent_text phải đi cùng nhau")
        return self


class Timeline(_Model):
    version: Literal[1]
    canvas: Canvas = Field(default_factory=Canvas)
    clips: Annotated[list[Clip], Field(min_length=1)]
    audio: AudioMix = Field(default_factory=AudioMix)
    texts: list[TextItem] = Field(default_factory=list)
    brand: Brand | None = None
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _clips_outlast_transitions(self) -> Timeline:
        last = len(self.clips) - 1
        for i, c in enumerate(self.clips):
            prev = self.clips[i - 1] if i > 0 else None
            head = prev.transition_duration if prev and prev.transition != "none" else 0.0
            tail = c.transition_duration if i < last and c.transition != "none" else 0.0
            if c.duration <= head + tail + 0.05:
                raise ValueError(
                    f"clips.{i}: clip dài {c.duration:.2f} s, không đủ cho chuyển cảnh "
                    f"({head + tail:.2f} s) cộng ít nhất 0,05 s hình riêng"
                )
        return self


def _format_error(err: ValidationError) -> str:
    lines = []
    for item in err.errors():
        loc = ".".join(str(p) for p in item["loc"]) or "(gốc)"
        lines.append(f"{loc}: {item['msg']}")
    return "Timeline không hợp lệ:\n" + "\n".join(lines)


def load_timeline(data: dict | str | Path) -> Timeline:
    if isinstance(data, (str, Path)):
        data = json.loads(Path(data).read_text("utf-8"))
    try:
        return Timeline.model_validate(data)
    except ValidationError as err:
        raise TimelineError(_format_error(err)) from None


def dump_timeline(timeline: Timeline, path: Path) -> None:
    payload = timeline.model_dump(mode="json", by_alias=True)
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def timeline_duration(timeline: Timeline) -> float:
    """Tổng độ dài clip trừ phần chồng của chuyển cảnh (clip cuối không chuyển)."""
    total = sum(c.duration for c in timeline.clips)
    overlap = sum(c.transition_duration for c in timeline.clips[:-1] if c.transition != "none")
    return round(total - overlap, 6)
