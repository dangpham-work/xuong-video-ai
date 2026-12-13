"""Mẫu đã lưu (T6.6): kiểm và làm sạch ô nhập trước khi lưu. Không biết HTTP."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "mau_da_luu.yaml"


@lru_cache(maxsize=1)
def settings() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def clean(recipe, name, inputs) -> tuple[str, dict, dict]:
    """Trả (tên, ô nhập đã làm sạch, lỗi). Bỏ ô file và ô không có trong công thức."""
    conf = settings()
    errors: dict[str, str] = {}
    name = to_nfc(str(name or "")).strip()
    if not name:
        errors["name"] = "Đặt tên cho mẫu"
    elif len(name) > conf["name_max"]:
        errors["name"] = f"Tên dài quá {conf['name_max']} ký tự"
    out: dict = {}
    types = {i.key: i.type for i in recipe.inputs}
    for key, value in (inputs or {}).items() if isinstance(inputs, dict) else []:
        kind = types.get(key)
        if kind is None or kind == "files":
            continue
        if isinstance(value, bool) or isinstance(value, int | float):
            out[key] = value
        elif isinstance(value, str):
            value = to_nfc(value)
            if len(value) > conf["value_max"]:
                errors[key] = f"Ô này dài quá {conf['value_max']} ký tự"
            out[key] = value
        else:
            errors[key] = "Giá trị không hợp lệ"
    if not isinstance(inputs, dict):
        errors["inputs"] = "Ô nhập không hợp lệ"
    return name, out, errors
