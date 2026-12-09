"""Hàng đợi job của Xưởng trên Redis, để worker chạy ở tiến trình riêng (T2.8).

`push` đưa đường dẫn job vào đầu danh sách; worker `pop` bằng BLMOVE sang danh sách
"đang xử lý" và `ack` khi xong. Worker chết giữa chừng thì lần khởi động sau `recover`
đưa job dở dang về hàng đợi, nên khởi động lại không làm mất job (đề bài dòng 389).
"""

from __future__ import annotations

from pathlib import Path

QUEUE_NAME = "xvai:jobs"


class JobQueue:
    def __init__(self, client, name: str = QUEUE_NAME):
        self.client, self.name, self.processing_name = client, name, f"{name}:processing"

    def push(self, job_dir: Path | str) -> None:
        self.client.lpush(self.name, str(job_dir))

    def pop(self, timeout: float = 5) -> str | None:
        item = self.client.blmove(self.name, self.processing_name, timeout, "RIGHT", "LEFT")
        return item.decode() if isinstance(item, bytes) else item

    def ack(self, item: str) -> None:
        self.client.lrem(self.processing_name, 1, item)

    def processing(self) -> list[str]:
        return [x.decode() if isinstance(x, bytes) else x for x in self.client.lrange(self.processing_name, 0, -1)]

    def recover(self) -> int:
        """Đưa mọi job đang xử lý dở về cuối phía lấy ra của hàng đợi (chạy trước tiên)."""
        moved = 0
        while self.client.lmove(self.processing_name, self.name, "RIGHT", "RIGHT") is not None:
            moved += 1
        return moved


def default_queue() -> JobQueue:
    import redis

    from app.controllers.v1.video import redis_url  # cùng cấu hình Redis với repo gốc

    return JobQueue(redis.Redis.from_url(redis_url, decode_responses=True))
