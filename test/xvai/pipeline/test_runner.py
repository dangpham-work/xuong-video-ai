import json

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.recipe import Recipe, RecipeInputError
from app.xvai.pipeline.runner import (
    evaluate_when,
    render_template,
    resume_job,
    run_recipe,
    start_job,
)
from app.xvai.pipeline.station import StationError

from .test_recipe import RECIPES


def recipe(steps, inputs=None) -> Recipe:
    return Recipe.model_validate({"id": "t", "title": "T", "inputs": inputs or [], "steps": steps})


def job_json(ctx) -> dict:
    return json.loads((ctx.job_dir / "job.json").read_text("utf-8"))


def test_runs_steps_in_order_and_records_state(tmp_path, fake_stations):
    ctx = start_job("demo", {"product_name": "Áo thun"}, tmp_path, RECIPES)
    raw = job_json(ctx)
    assert raw["recipe_id"] == "demo"
    assert raw["stations"]["echo"]["status"] == "done"
    assert raw["stations"]["echo"]["notes"] == ["đã nhắc lại"]
    assert raw["stations"]["upper"]["fallback"] == "thu_cong"
    assert raw["data"]["upper"]["text"] == "ÁO THUN"
    assert raw["stations"]["echo"]["started_at"] and raw["stations"]["echo"]["ended_at"]


def test_when_false_marks_skipped(tmp_path, fake_stations):
    ctx = start_job("demo", {"product_name": "Áo", "shout": False}, tmp_path, RECIPES)
    assert ctx.stations["upper"].status == "skipped"
    assert "upper" not in fake_stations


def test_invalid_inputs_rejected_before_job_created(tmp_path):
    with pytest.raises(RecipeInputError):
        start_job("demo", {}, tmp_path, RECIPES)
    assert not any(tmp_path.iterdir())


def test_template_keeps_type_for_single_expression(tmp_path):
    ctx = JobContext.create(tmp_path, {"variants": 3, "clips": ["a", "b"], "name": "Áo"})
    assert render_template("${inputs.variants}", ctx) == 3
    assert render_template("${inputs.clips}", ctx) == ["a", "b"]
    assert render_template("Mua ${inputs.name} x${inputs.variants}", ctx) == "Mua Áo x3"
    assert render_template({"a": ["${inputs.name}"]}, ctx) == {"a": ["Áo"]}
    assert render_template(5, ctx) == 5


def test_template_reads_step_data(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    ctx.data["echo"] = {"text": "xin chào"}
    assert render_template("${steps.echo.text}", ctx) == "xin chào"


@pytest.mark.parametrize("expr", ["${inputs.khong_co}", "${steps.echo.x}", "${os.system}", "${inputs}"])
def test_template_missing_variable_raises(tmp_path, expr):
    ctx = JobContext.create(tmp_path, {"a": 1})
    ctx.data["echo"] = {"text": "x"}
    with pytest.raises(StationError):
        render_template(expr, ctx)


@pytest.mark.parametrize("value, expected", [
    (None, True), (True, True), (False, False), ("false", False), ("0", False), ("", False), ("yes", True), (0, False),
])
def test_evaluate_when(tmp_path, value, expected):
    ctx = JobContext.create(tmp_path, {"flag": value})
    expr = None if value is None else "${inputs.flag}"
    assert evaluate_when(expr, ctx) is expected


def test_station_error_marks_failed_and_saves(tmp_path, fake_stations):
    r = recipe([{"use": "echo", "with": {"text": "x"}}, {"use": "boom"}])
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(StationError):
        run_recipe(r, ctx)
    raw = job_json(ctx)
    assert raw["stations"]["echo"]["status"] == "done"
    assert raw["stations"]["boom"]["status"] == "failed"
    assert raw["stations"]["boom"]["error"] == "Trạm thử bị lỗi"


def test_unexpected_error_hides_details(tmp_path, fake_stations):
    r = recipe([{"use": "crash"}])
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(RuntimeError):
        run_recipe(r, ctx)
    err = job_json(ctx)["stations"]["crash"]["error"]
    assert err == "Lỗi hệ thống ở trạm crash" and "bí mật" not in err


def test_unknown_station_fails_cleanly(tmp_path, fake_stations):
    r = recipe([{"use": "khong_co_tram"}])
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(StationError):
        run_recipe(r, ctx)
    assert job_json(ctx)["stations"]["khong_co_tram"]["status"] == "failed"


def test_resume_skips_done_stations(tmp_path, fake_stations, monkeypatch):
    import app.xvai.pipeline.runner as runner

    r = recipe([{"use": "echo", "with": {"text": "x"}}, {"use": "boom"}])
    monkeypatch.setattr(runner, "load_recipe", lambda rid, d=None: r)
    ctx = JobContext.create(tmp_path, {}, recipe_id="t")
    with pytest.raises(StationError):
        run_recipe(r, ctx)
    # sửa nguyên nhân rồi chạy lại
    raw = job_json(ctx)
    raw["inputs"]["fixed"] = True
    (ctx.job_dir / "job.json").write_text(json.dumps(raw, ensure_ascii=False), "utf-8")
    again = resume_job(ctx.job_dir)
    assert fake_stations["echo"] == 1  # trạm đã xong không chạy lại
    assert fake_stations["boom"] == 2
    assert again.stations["boom"].status == "done" and again.stations["boom"].error is None


def test_progress_callback_called_for_each_state(tmp_path, fake_stations):
    seen = []
    r = recipe([{"use": "echo", "with": {"text": "x"}}, {"use": "upper", "when": "false", "with": {"text": "x"}}])
    run_recipe(r, JobContext.create(tmp_path, {}), on_progress=lambda sid, st: seen.append((sid, st.status)))
    assert seen == [("echo", "running"), ("echo", "done"), ("upper", "skipped")]


def test_second_runner_on_same_job_is_refused(tmp_path, fake_stations):
    # Lỗi I4: bấm "Chạy tiếp" hai lần → hai luồng chạy cùng trạm trên một thư mục.
    from app.xvai.pipeline.context import JobBusyError, job_lock
    from app.xvai.pipeline.recipe import load_recipe, validate_inputs
    inputs = validate_inputs(load_recipe("demo", RECIPES), {"product_name": "Áo"})
    ctx = JobContext.create(tmp_path, inputs, recipe_id="demo")
    before = (ctx.job_dir / "job.json").read_text("utf-8")
    with job_lock(ctx.job_dir):
        with pytest.raises(JobBusyError):
            resume_job(ctx.job_dir, RECIPES)
    assert (ctx.job_dir / "job.json").read_text("utf-8") == before
    resume_job(ctx.job_dir, RECIPES)  # khóa đã nhả: chạy được


# --- T6.1: trạm dừng chờ người (duyệt kịch bản) ---

def test_paused_station_stops_run_without_failing(tmp_path, fake_stations, monkeypatch):
    from app.xvai.pipeline import station as station_mod
    from app.xvai.pipeline.station import StationPaused, StationResult

    def gate(ctx, params):
        if not ctx.data.get("gate", {}).get("ok"):
            ctx.data["gate"] = {"waiting": True}
            raise StationPaused("Chờ bạn duyệt kịch bản")
        return StationResult()

    station_mod._REGISTRY["gate"] = gate
    r = recipe([{"use": "echo", "with": {"text": "a"}}, {"use": "gate"}, {"use": "upper", "with": {"text": "b"}}])
    ctx = JobContext.create(tmp_path, {})
    run_recipe(r, ctx)  # không ném lỗi
    assert ctx.stations["echo"].status == "done"
    assert ctx.stations["gate"].status == "pending"
    assert ctx.stations["gate"].notes == ["Chờ bạn duyệt kịch bản"]
    assert "upper" not in ctx.stations
    assert job_json(ctx)["data"]["gate"] == {"waiting": True}

    ctx.data["gate"] = {"ok": True}
    ctx.save()
    run_recipe(r, JobContext.load(ctx.job_dir))
    again = JobContext.load(ctx.job_dir)
    assert again.stations["gate"].status == "done" and again.stations["upper"].status == "done"
    assert fake_stations["echo"] == 1  # trạm đã xong không chạy lại
