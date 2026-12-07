"""Lệnh quản trị trên máy chủ: `python -m app.xvai.saas.admin promote|demote <email>`.

Quyền quản trị chỉ cấp bằng lệnh này (cần quyền vào máy chủ và database), không qua API.
"""

from __future__ import annotations

import sys
import unicodedata

from sqlalchemy import select

from app.xvai.saas.db import session_scope
from app.xvai.saas.models import User


def set_role(email: str, role: str) -> bool:
    email = unicodedata.normalize("NFC", email).strip().lower()
    with session_scope() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            return False
        user.role = role
    return True


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("promote", "demote"):
        print("Cách dùng: python -m app.xvai.saas.admin promote|demote <email>", file=sys.stderr)
        return 2
    ok = set_role(argv[1], "admin" if argv[0] == "promote" else "user")
    print("Đã cập nhật quyền" if ok else "Không tìm thấy tài khoản", file=sys.stderr if not ok else sys.stdout)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
