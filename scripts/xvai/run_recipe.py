"""Chạy một công thức từ dòng lệnh.

Ví dụ:
    uv run python scripts/xvai/run_recipe.py ban_hang_tu_clip \\
        --input product_name="Áo thun cotton" --input highlights="mát" \\
        --file clips=clip1.mp4 --file clips=anh.jpg
    uv run python scripts/xvai/run_recipe.py --resume storage/xvai_jobs/<job_id>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _pair(text: str) -> tuple[str, str]:
    key, sep, value = text.partition("=")
    if not sep or not key.strip():
        raise SystemExit(f"Sai dạng key=value: {text!r}")
    return key.strip(), value


def collect_inputs(inputs: list[str], files: list[str]) -> dict:
    raw: dict = {}
    for item in inputs:
        key, value = _pair(item)
        raw[key] = value
    for item in files:
        key, value = _pair(item)
        path = Path(value).expanduser()
        if not path.is_file():
            raise SystemExit(f"Không thấy file: {value}")
        raw.setdefault(key, []).append(str(path.resolve()))
    return raw


def _progress(step_id: str, state) -> None:
    extra = f" (dự phòng: {state.fallback})" if state.fallback else ""
    err = f" – {state.error}" if state.error else ""
    print(f"  {step_id}: {state.status}{extra}{err}", flush=True)


def main(argv: list[str] | None = None) -> int:
    from app.utils import utils
    from app.xvai.pipeline.recipe import RecipeError, RecipeInputError
    from app.xvai.pipeline.runner import resume_job, start_job
    from app.xvai.pipeline.station import StationError

    parser = argparse.ArgumentParser(description="Chạy công thức của Xưởng Video AI")
    parser.add_argument("recipe_id", nargs="?", help="ví dụ ban_hang_tu_clip")
    parser.add_argument("--input", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--file", action="append", default=[], metavar="KEY=PATH")
    parser.add_argument("--resume", metavar="JOB_DIR", help="chạy tiếp job từ trạm lỗi")
    parser.add_argument("--root", default=utils.storage_dir("xvai_jobs"), help="thư mục chứa job")
    opts = parser.parse_args(argv)

    try:
        if opts.resume:
            print(f"Chạy tiếp job {Path(opts.resume).name}")
            ctx = resume_job(Path(opts.resume), on_progress=_progress)
        else:
            if not opts.recipe_id:
                parser.error("cần recipe_id hoặc --resume")
            raw = collect_inputs(opts.input, opts.file)
            ctx = start_job(opts.recipe_id, raw, Path(opts.root), on_progress=_progress)
    except RecipeInputError as err:
        errors = err.errors.values() if isinstance(err.errors, dict) else err.errors
        print("Ô nhập chưa đúng:\n" + "\n".join(f"  - {e}" for e in errors), file=sys.stderr)
        return 2
    except (RecipeError, StationError) as err:
        print(f"Lỗi: {err}", file=sys.stderr)
        return 1
    failed = [k for k, s in ctx.stations.items() if s.status == "failed"]
    print(f"job_id: {ctx.job_id}")
    print(f"Đầu ra: {ctx.job_dir / 'output'}")
    if failed:
        print(f"Trạm lỗi: {', '.join(failed)}. Chạy tiếp: --resume {ctx.job_dir}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
