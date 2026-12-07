"""Xưởng Video AI (T2.12): test của repo gốc trong thư mục này viết cho bộ dựng MoviePy.

Từ GĐ2 luồng cũ mặc định dùng bộ dựng FFmpeg (`xvai_render_backend = "ffmpeg"`). Các test
ở đây giả lập hàm MoviePy (`app.services.video.*`) với file giả, nên cố định lại backend
MoviePy cho chúng; bộ dựng FFmpeg có test riêng ở `test/xvai/` và smoke chạy thật.
File mới, không sửa test nào của repo gốc (để dễ lấy bản vá từ `upstream`).
"""

import pytest


@pytest.fixture(autouse=True)
def _xvai_pin_moviepy_backend(monkeypatch):
    from app.services import task
    from app.services.render_backend import LocalMoviePyBackend

    monkeypatch.setattr(task, "_render_backend", LocalMoviePyBackend())
