"""T3.8: đủ 6 công thức, giá, và chỉ thu credit cho phần đã giao."""

import pytest

from app.xvai.api import list_recipes
from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.pipeline.recipe import RECIPES_DIR, load_recipe
from app.xvai.pipeline.station import StationError, load_builtin_stations, registered_stations
from app.xvai.saas import credit
from app.xvai.stations import export, ingest

SIX = {"ban_hang_tu_clip", "cat_livestream", "edit_noi_chuyen", "ban_dia_hoa_video", "anh_thanh_video", "avatar_ban_hang"}


def test_six_recipes_listed_priced_and_wired():
    load_builtin_stations()
    assert {r["id"] for r in list_recipes()["recipes"]} == SIX == set(credit.price_table()["recipes"])
    for rid in SIX:
        recipe, price = load_recipe(rid), credit.price_table()["recipes"][rid]
        assert {s.use for s in recipe.steps} <= set(registered_stations())
        assert credit.estimate(rid, {}) > 0
        keys, steps = {i.key for i in recipe.inputs}, {s.id for s in recipe.steps}
        assert set(price.get("options") or {}) <= keys
        assert set((price.get("option_stations") or {}).values()) | set(price.get("ai_stations") or {}) <= steps


def test_every_station_has_vietnamese_name_on_web():
    text = (RECIPES_DIR.parent / "web" / "src" / "lib" / "stations.ts").read_text("utf-8")
    for rid in SIX:
        for step in load_recipe(rid).steps:
            assert f"  {step.id}: " in text, step.id


def _done(tmp_path, rid, inputs, videos, fallback=(), skipped=()):
    c = JobContext.create(tmp_path, inputs, recipe_id=rid)
    for s in load_recipe(rid).steps:
        c.stations[s.id] = StationState(status="skipped" if s.id in skipped else "done",
                                        fallback="x" if s.id in fallback else None)
    c.data["render"] = {"videos": [{}] * videos}
    return c


@pytest.mark.parametrize("rid,inputs,videos,fallback,expected", [
    ("ban_hang_tu_clip", {"variants": 3, "duration": 30}, 3, ("silence_cut", "script"), 15),
    ("ban_hang_tu_clip", {"variants": 3, "duration": 30}, 2, (), 10),
    ("cat_livestream", {"variants": 5}, 3, (), 15),
    ("avatar_ban_hang", {"variants": 1, "duration": 30}, 1, (), 18),
    ("avatar_ban_hang", {"variants": 1, "duration": 30}, 1, ("lipsync",), 6),
    ("anh_thanh_video", {"variants": 1, "duration": 20, "ai_motion": True}, 1, (), 20),
    ("anh_thanh_video", {"variants": 1, "duration": 20, "ai_motion": True}, 1, ("motion",), 5),
])
def test_only_delivered_work_is_charged(tmp_path, rid, inputs, videos, fallback, expected):
    held = credit.estimate(rid, inputs)
    assert credit.actual(_done(tmp_path, rid, inputs, videos, fallback), held) == expected <= held


def test_actual_never_exceeds_hold(tmp_path):
    assert credit.actual(_done(tmp_path, "ban_hang_tu_clip", {"variants": 3}, 3), 4) == 4


@pytest.mark.ffmpeg
def test_source_longer_than_declared_is_rejected(tmp_path, media):
    c = JobContext.create(tmp_path / "j", {})
    (c.job_dir / "uploads").mkdir()
    media.video("a.mp4", seconds=5.0).rename(c.job_dir / "uploads" / "a.mp4")
    with pytest.raises(StationError, match="dài 5 giây"):
        ingest.run_ingest(c, {"files": ["uploads/a.mp4"], "max_duration": 2})


def test_all_fallback_codes_have_vietnamese_text():
    known = export.load_labels()["fallbacks"]
    for code in ("khong_phu_de", "giua_khung", "giu_nen_goc", "ken_burns", "anh_tinh", "tieng_goc_nho", "giu_chu_cu",
                 "cau_dai"):
        assert code in known
