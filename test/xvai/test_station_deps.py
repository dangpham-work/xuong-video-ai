"""Gói của các trạm GĐ1 (Kế hoạch 1, mục 6 dòng 2, Đăng duyệt 07/12/2026).

Thiếu gói thì trạm lặng lẽ chạy dự phòng, nên kiểm thẳng là gói có mặt.
"""

import importlib

import pytest


@pytest.mark.parametrize("module", ["yt_dlp", "scenedetect", "cv2", "json_repair"])
def test_station_dependency_installed(module):
    importlib.import_module(module)
