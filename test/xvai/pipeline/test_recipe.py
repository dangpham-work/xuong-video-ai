from pathlib import Path

import pytest

from app.xvai.pipeline.recipe import (
    RecipeError,
    RecipeInputError,
    load_recipe,
    validate_inputs,
)

RECIPES = Path(__file__).resolve().parents[1] / "data" / "recipes"


def write(tmp_path, text: str) -> Path:
    p = tmp_path / "r.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_load_demo_recipe():
    r = load_recipe("demo", RECIPES)
    assert r.id == "demo"
    assert [s.use for s in r.steps] == ["echo", "upper"]
    assert r.steps[0].with_ == {"text": "${inputs.product_name}", "n": "${inputs.variants}"}
    assert r.steps[1].id == "upper" and r.steps[1].when == "${inputs.shout}"


def test_step_ids_must_be_unique(tmp_path):
    p = write(tmp_path, "id: x\ntitle: X\nsteps:\n  - {use: echo}\n  - {use: echo}\n")
    with pytest.raises(RecipeError, match="echo"):
        load_recipe(p)


def test_same_station_twice_with_explicit_ids(tmp_path):
    p = write(tmp_path, "id: x\ntitle: X\nsteps:\n  - {use: echo, id: a}\n  - {use: echo, id: b}\n")
    assert [s.id for s in load_recipe(p).steps] == ["a", "b"]


@pytest.mark.parametrize("rid", ["../x", "a/b", "Demo", ""])
def test_recipe_id_rejects_path(rid):
    with pytest.raises(RecipeError):
        load_recipe(rid, RECIPES)


def test_missing_recipe_file():
    with pytest.raises(RecipeError, match="khong_co"):
        load_recipe("khong_co", RECIPES)


def test_validate_inputs_fills_defaults():
    r = load_recipe("demo", RECIPES)
    v = validate_inputs(r, {"product_name": "Áo"})
    assert v == {"product_name": "Áo", "variants": 3, "shout": True, "style": "a", "clips": []}


def test_validate_inputs_errors_in_vietnamese():
    r = load_recipe("demo", RECIPES)
    with pytest.raises(RecipeInputError) as e:
        validate_inputs(r, {})
    assert e.value.errors["product_name"] == "Chưa điền «Tên sản phẩm»"


def test_blank_required_text_counts_as_missing():
    r = load_recipe("demo", RECIPES)
    with pytest.raises(RecipeInputError):
        validate_inputs(r, {"product_name": "   "})


def test_number_out_of_range():
    r = load_recipe("demo", RECIPES)
    with pytest.raises(RecipeInputError) as e:
        validate_inputs(r, {"product_name": "Áo", "variants": 9})
    assert "variants" in e.value.errors


def test_number_from_string_and_bad_number():
    r = load_recipe("demo", RECIPES)
    assert validate_inputs(r, {"product_name": "Áo", "variants": "4"})["variants"] == 4
    with pytest.raises(RecipeInputError):
        validate_inputs(r, {"product_name": "Áo", "variants": "ba"})


def test_checkbox_from_string():
    r = load_recipe("demo", RECIPES)
    assert validate_inputs(r, {"product_name": "Áo", "shout": "false"})["shout"] is False


def test_select_must_be_option():
    r = load_recipe("demo", RECIPES)
    with pytest.raises(RecipeInputError) as e:
        validate_inputs(r, {"product_name": "Áo", "style": "c"})
    assert "style" in e.value.errors


def test_text_inputs_nfc():
    r = load_recipe("demo", RECIPES)
    assert validate_inputs(r, {"product_name": "Áo"})["product_name"] == "Áo"


def test_unknown_input_key_rejected():
    r = load_recipe("demo", RECIPES)
    with pytest.raises(RecipeInputError) as e:
        validate_inputs(r, {"product_name": "Áo", "la": 1})
    assert "la" in e.value.errors


ONE_OF = """id: x
title: X
inputs:
  - {key: clips, label: "Clip", type: files}
  - {key: video_links, label: "Link video", type: textarea}
require_one_of:
  - [clips, video_links]
steps:
  - {use: echo}
"""


def test_require_one_of_accepts_either():
    from app.xvai.pipeline.recipe import Recipe
    import yaml

    recipe = Recipe.model_validate(yaml.safe_load(ONE_OF))
    assert validate_inputs(recipe, {"clips": ["a.mp4"]})["video_links"] is None
    assert validate_inputs(recipe, {"video_links": "https://vidu.vn/v"})["clips"] == []


def test_require_one_of_rejects_both_empty():
    from app.xvai.pipeline.recipe import Recipe
    import yaml

    recipe = Recipe.model_validate(yaml.safe_load(ONE_OF))
    with pytest.raises(RecipeInputError) as err:
        validate_inputs(recipe, {"video_links": "   "})
    assert err.value.errors["clips"] == "Cần «Clip» hoặc «Link video»"


def test_require_one_of_unknown_key_rejected():
    from app.xvai.pipeline.recipe import Recipe
    import yaml

    with pytest.raises(ValueError):
        Recipe.model_validate(yaml.safe_load(ONE_OF.replace("[clips, video_links]", "[clips, khong_co]")))


def test_sales_recipe_accepts_link_only():
    from app.xvai.pipeline.recipe import load_recipe as load

    recipe = load("ban_hang_tu_clip", Path(__file__).resolve().parents[3] / "recipes")
    out = validate_inputs(recipe, {"video_links": "https://vidu.vn/v", "product_name": "Áo", "highlights": "Mát"})
    assert out["clips"] == []
    with pytest.raises(RecipeInputError):
        validate_inputs(recipe, {"product_name": "Áo", "highlights": "Mát"})
