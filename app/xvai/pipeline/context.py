"""Hồ sơ job (`job_context`) của đường ống trạm.

Mỗi job có một thư mục riêng:

    <root>/<job_id>/
        job.json          trạng thái job: inputs, dữ liệu và trạng thái từng trạm
        workspace_temp/   file trung gian, mỗi trạm một thư mục con
        output/           thành phẩm

`data` chỉ chứa giá trị ghi được ra JSON; đường dẫn ghi dạng tương đối với
thư mục job, nên đọc lại `job.json` là đủ để chạy tiếp từ trạm bị lỗi.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

StationStatus = Literal["pending", "running", "done", "failed", "skipped"]

JOB_FILE = "job.json"
TEMP_DIR = "workspace_temp"
OUTPUT_DIR = "output"
CANCEL_FILE = "cancel"  # khách bấm hủy: bộ chạy dừng trước trạm kế tiếp (T6.3)
_STATION_NAME = re.compile(r"^[a-z0-9_]+$")


LOCK_FILE = ".lock"


class JobBusyError(RuntimeError):
    """Job đang được một bộ chạy khác xử lý."""


@contextlib.contextmanager
def job_lock(job_dir: Path):
    """Khóa độc quyền một job (flock, không chờ). Đang bị giữ thì ném JobBusyError.
    Khóa tự nhả khi tiến trình chết, nên không kẹt sau sự cố."""
    fd = os.open(Path(job_dir) / LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise JobBusyError("Job đang chạy, chờ xong rồi thử lại") from None
        yield
    finally:
        os.close(fd)


def job_busy(job_dir: Path) -> bool:
    try:
        with job_lock(job_dir):
            return False
    except JobBusyError:
        return True


def _read_umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


# Đọc một lần lúc import: os.umask đổi cả tiến trình, gọi lúc có nhiều luồng là không an toàn.
_UMASK = _read_umask()


class UnsafePathError(ValueError):
    """Đường dẫn trỏ ra ngoài thư mục job."""


@dataclass
class StationState:
    status: StationStatus = "pending"
    started_at: str | None = None
    ended_at: str | None = None
    fallback: str | None = None
    notes: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class JobContext:
    job_id: str
    job_dir: Path
    inputs: dict = field(default_factory=dict)
    data: dict[str, dict] = field(default_factory=dict)
    stations: dict[str, StationState] = field(default_factory=dict)
    recipe_id: str | None = None

    @classmethod
    def create(
        cls,
        root: Path,
        inputs: dict,
        job_id: str | None = None,
        recipe_id: str | None = None,
    ) -> JobContext:
        job_id = job_id or str(uuid.uuid4())
        if not _STATION_NAME.match(job_id.replace("-", "_")):
            raise UnsafePathError(f"job_id không hợp lệ: {job_id!r}")
        job_dir = Path(root) / job_id
        (job_dir / TEMP_DIR).mkdir(parents=True, exist_ok=True)
        (job_dir / OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
        ctx = cls(job_id=job_id, job_dir=job_dir, inputs=dict(inputs), recipe_id=recipe_id)
        ctx.save()
        return ctx

    @classmethod
    def load(cls, job_dir: Path) -> JobContext:
        job_dir = Path(job_dir)
        raw = json.loads((job_dir / JOB_FILE).read_text("utf-8"))
        return cls(
            job_id=raw["job_id"],
            job_dir=job_dir,
            inputs=raw.get("inputs", {}),
            data=raw.get("data", {}),
            stations={k: StationState(**v) for k, v in raw.get("stations", {}).items()},
            recipe_id=raw.get("recipe_id"),
        )

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "recipe_id": self.recipe_id,
            "inputs": self.inputs,
            "stations": {k: asdict(v) for k, v in self.stations.items()},
            "data": self.data,
        }

    def save(self) -> None:
        """Ghi `job.json` nguyên tử: ghi file tạm rồi đổi tên."""
        target = self.job_dir / JOB_FILE
        fd, tmp = tempfile.mkstemp(prefix=f".{JOB_FILE}.", suffix=".tmp", dir=self.job_dir)
        try:
            os.fchmod(fd, 0o666 & ~_UMASK)  # mkstemp tạo 0600; job.json theo umask như file thường
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(self.to_dict(), ensure_ascii=False, indent=2))
            os.replace(tmp, target)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def resolve(self, rel: str) -> Path:
        """Đổi đường dẫn tương đối thành tuyệt đối, chặn mọi lối ra ngoài job."""
        rel_path = Path(rel)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            raise UnsafePathError(f"Đường dẫn không hợp lệ: {rel!r}")
        root = self.job_dir.resolve()
        full = (root / rel_path).resolve()
        if not full.is_relative_to(root):
            raise UnsafePathError(f"Đường dẫn trỏ ra ngoài job: {rel!r}")
        return full

    def relpath(self, path: Path) -> str:
        full = Path(path).resolve()
        root = self.job_dir.resolve()
        if not full.is_relative_to(root):
            raise UnsafePathError(f"Đường dẫn nằm ngoài job: {str(path)!r}")
        return full.relative_to(root).as_posix()

    def temp_dir(self, station: str) -> Path:
        if not _STATION_NAME.match(station):
            raise UnsafePathError(f"Tên trạm không hợp lệ: {station!r}")
        path = self.resolve(f"{TEMP_DIR}/{station}")
        path.mkdir(parents=True, exist_ok=True)
        return path
