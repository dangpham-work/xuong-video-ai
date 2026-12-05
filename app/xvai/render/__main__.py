"""Dựng một Timeline từ dòng lệnh.

    uv run python -m app.xvai.render <timeline.json> <ra.mp4> [--base THƯ_MỤC] [--encoder libx264]

`--base` là thư mục mà các đường dẫn `src` trong Timeline tính từ đó (mặc định:
thư mục chứa file Timeline).
"""

import argparse
import sys
from pathlib import Path

from app.xvai.pipeline.timeline import TimelineError, load_timeline
from app.xvai.render.runner import RenderError, render_timeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.xvai.render")
    parser.add_argument("timeline", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--base", type=Path, default=None)
    parser.add_argument("--encoder", default=None)
    opts = parser.parse_args(argv)
    try:
        t = load_timeline(opts.timeline)
        res = render_timeline(t, opts.base or opts.timeline.parent, opts.out, encoder=opts.encoder)
    except (TimelineError, RenderError) as err:
        print(err, file=sys.stderr)
        return 1
    print(f"Đã dựng {res.video} trong {res.seconds} giây (encoder {res.encoder})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
