import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "xvai" / "run_recipe.py"


@pytest.fixture(scope="module")
def cli():
    spec = importlib.util.spec_from_file_location("run_recipe", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_collect_inputs_and_files(cli, tmp_path):
    a, b = tmp_path / "a.mp4", tmp_path / "b.jpg"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    raw = cli.collect_inputs(["product_name=Áo thun = mát", "variants=2"], [f"clips={a}", f"clips={b}"])
    assert raw == {"product_name": "Áo thun = mát", "variants": "2", "clips": [str(a), str(b)]}


@pytest.mark.parametrize("bad", ["khongcodau", "=x"])
def test_bad_input_rejected(cli, bad):
    with pytest.raises(SystemExit):
        cli.collect_inputs([bad], [])


def test_missing_file_rejected(cli, tmp_path):
    with pytest.raises(SystemExit):
        cli.collect_inputs([], [f"clips={tmp_path / 'khong_co.mp4'}"])


def test_main_reports_input_errors(cli, tmp_path, capsys):
    code = cli.main(["ban_hang_tu_clip", "--input", "highlights=x", "--root", str(tmp_path)])
    assert code == 2 and "Tên sản phẩm" in capsys.readouterr().err
