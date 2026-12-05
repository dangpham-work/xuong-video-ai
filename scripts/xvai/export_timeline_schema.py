"""Ghi JSON Schema của Timeline v1 ra config/xvai/schemas/timeline.v1.schema.json.

Chạy lại mỗi khi sửa model trong app/xvai/pipeline/timeline.py:
    uv run python scripts/xvai/export_timeline_schema.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.xvai.pipeline.timeline import SCHEMA_PATH, Timeline  # noqa: E402


def main() -> None:
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = Timeline.model_json_schema(by_alias=True)
    SCHEMA_PATH.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã ghi {SCHEMA_PATH}")


if __name__ == "__main__":
    main()
