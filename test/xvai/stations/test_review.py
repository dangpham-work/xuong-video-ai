"""T6.1: trạm `review` dừng job tới khi khách duyệt kịch bản."""

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.recipe import load_recipe
from app.xvai.pipeline.station import StationPaused
from app.xvai.stations.review import run_review


def test_waits_until_approved(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(StationPaused):
        run_review(ctx, {})
    assert ctx.data["review"]["waiting"] is True
    ctx.data["review"]["approved"] = True
    run_review(ctx, {})
    assert ctx.data["review"]["waiting"] is False


@pytest.mark.parametrize("rid", ["ban_hang_tu_clip", "anh_thanh_video", "avatar_ban_hang"])
def test_recipes_review_between_compliance_and_tts(rid):
    r = load_recipe(rid)
    uses = [s.use for s in r.steps]
    i = uses.index("review")
    assert uses[i - 1] == "compliance" and uses[i + 1] == "tts"
    step = r.steps[i]
    assert step.when == "${inputs.review_script}"
    field = next(f for f in r.inputs if f.key == "review_script")
    assert field.type == "checkbox" and field.default is False  # web tự bật; CLI, API không treo chờ người
    speed = next(f for f in r.inputs if f.key == "voice_speed")
    assert (speed.min, speed.max, speed.default) == (0.8, 1.3, 1.0)
    assert r.steps[i + 1].with_["rate"] == "${inputs.voice_speed}"
