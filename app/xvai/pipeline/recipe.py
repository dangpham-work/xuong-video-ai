"""Công thức (Recipe YAML): ô nhập liệu và danh sách bước gọi trạm.

Web app (Giai đoạn 2) sinh form từ `inputs`; bộ chạy (`runner.py`) chạy
`steps` theo thứ tự. Mẫu đầy đủ: `recipes/ban_hang_tu_clip.yaml`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.xvai.vi_text import to_nfc

RECIPES_DIR = Path(__file__).resolve().parents[3] / "recipes"
_ID = re.compile(r"^[a-z0-9_]+$")
_FALSE = {"false", "0", "", "no", "off", "không"}

InputType = Literal["text", "textarea", "number", "checkbox", "select", "files"]


class RecipeError(ValueError):
    """Công thức không đọc được hoặc sai cấu trúc."""


class RecipeInputError(ValueError):
    """Ô nhập sai. `errors`: khóa ô → thông báo tiếng Việt."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class RecipeInput(_Model):
    key: str = Field(pattern=r"^[a-z0-9_]+$")
    label: str
    type: InputType
    required: bool = False
    default: Any = None
    options: list[str] | None = None
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def _check(self) -> RecipeInput:
        if self.type == "select" and not self.options:
            raise ValueError(f"ô {self.key!r} kiểu select cần options")
        return self


class RecipeStep(_Model):
    use: str = Field(pattern=r"^[a-z0-9_]+$")
    with_: dict[str, Any] = Field(default_factory=dict, alias="with")
    when: str | None = None
    id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")

    @model_validator(mode="after")
    def _default_id(self) -> RecipeStep:
        if self.id is None:
            self.id = self.use
        return self


class Recipe(_Model):
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    title: str
    description: str = ""
    inputs: list[RecipeInput] = Field(default_factory=list)
    # Mỗi nhóm: phải điền ít nhất một ô trong nhóm (vd. clip hoặc link video).
    require_one_of: list[list[str]] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> Recipe:
        for kind, names in (("bước", [s.id for s in self.steps]), ("ô", [i.key for i in self.inputs])):
            dup = sorted({n for n in names if names.count(n) > 1})
            if dup:
                raise ValueError(f"{kind} trùng tên: {', '.join(dup)} (đặt 'id' riêng cho từng bước)")
        keys = {i.key for i in self.inputs}
        for group in self.require_one_of:
            if len(group) < 2 or not set(group) <= keys:
                raise ValueError(f"require_one_of cần ít nhất hai ô có trong công thức: {group}")
        return self


def load_recipe(path_or_id: str | Path, recipes_dir: Path = RECIPES_DIR) -> Recipe:
    if isinstance(path_or_id, Path):
        path = path_or_id
    else:
        if not _ID.match(path_or_id):
            raise RecipeError(f"Mã công thức không hợp lệ: {path_or_id!r}")
        path = Path(recipes_dir) / f"{path_or_id}.yaml"
    if not path.is_file():
        raise RecipeError(f"Không tìm thấy công thức: {path_or_id}")
    try:
        raw = yaml.safe_load(path.read_text("utf-8"))
        return Recipe.model_validate(raw)
    except (yaml.YAMLError, ValidationError) as err:
        raise RecipeError(f"Công thức {path.name} sai cấu trúc: {err}") from None


def _coerce(field: RecipeInput, value: Any) -> Any:
    """Ép kiểu một ô; sai thì ném ValueError với thông báo tiếng Việt."""
    if field.type in ("text", "textarea"):
        return to_nfc(str(value)).strip()
    if field.type == "number":
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"«{field.label}» phải là số") from None
        if field.min is not None and num < field.min or field.max is not None and num > field.max:
            raise ValueError(f"«{field.label}» phải trong khoảng {field.min:g}–{field.max:g}")
        return int(num) if num.is_integer() else num
    if field.type == "checkbox":
        if isinstance(value, str):
            return value.strip().lower() not in _FALSE
        return bool(value)
    if field.type == "select":
        value = str(value)
        if value not in (field.options or []):
            raise ValueError(f"«{field.label}» phải là một trong: {', '.join(field.options or [])}")
        return value
    # files
    if isinstance(value, str):
        value = [value] if value else []
    return list(value)


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple)):
        return len(value) == 0
    return False


def validate_inputs(recipe: Recipe, raw: dict) -> dict:
    errors: dict[str, str] = {}
    fields = {f.key: f for f in recipe.inputs}
    for key in raw:
        if key not in fields:
            errors[key] = "Ô này không có trong công thức"
    result: dict[str, Any] = {}
    for key, field in fields.items():
        value = raw.get(key)
        if _is_empty(value):
            if field.required:
                errors[key] = f"Chưa điền «{field.label}»"
                continue
            value = field.default
            if value is None:
                result[key] = [] if field.type == "files" else None
                continue
        try:
            result[key] = _coerce(field, value)
            # Ô đánh dấu bắt buộc nghĩa là phải đánh dấu (xác nhận quyền, đồng ý).
            if field.type == "checkbox" and field.required and result[key] is not True:
                errors[key] = f"Cần xác nhận «{field.label}»"
        except ValueError as err:
            errors[key] = str(err)
    for group in recipe.require_one_of:
        if all(_is_empty(raw.get(k)) for k in group) and group[0] not in errors:
            errors[group[0]] = "Cần " + " hoặc ".join(f"«{fields[k].label}»" for k in group)
    if errors:
        raise RecipeInputError(errors)
    return result
