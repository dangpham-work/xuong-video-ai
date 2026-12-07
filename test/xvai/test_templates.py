import pytest

from app.xvai.templates import SalesTemplate, TemplateError, list_templates, load_template

FIVE = ["flash_sale", "hook_can_canh", "review_chan_that", "so_sanh_truoc_sau", "top_3_ly_do"]


def test_load_two_templates():
    a, b = load_template("hook_can_canh"), load_template("review_chan_that")
    assert isinstance(a, SalesTemplate) and a.id == "hook_can_canh" and a.title_vi
    assert a.canvas.width == 1080 and a.canvas.height == 1920 and a.canvas.fps == 30
    assert a.hook.style == "hook" and a.hook.max_seconds <= 3.0
    assert b.body.order in ("shuffle", "as_is")


def test_all_five_listed_and_valid():
    assert list_templates() == FIVE
    for tid in FIVE:
        assert load_template(tid).id == tid
    assert load_template("so_sanh_truoc_sau").extras.split_compare
    assert load_template("top_3_ly_do").extras.numbered
    assert load_template("flash_sale").extras.countdown


def test_unknown_template_lists_known():
    with pytest.raises(TemplateError) as err:
        load_template("khong_co")
    assert "hook_can_canh" in str(err.value)


@pytest.mark.parametrize("bad", ["../x", "a/b", "Hook", "", "a.yaml"])
def test_template_id_rejects_path(bad):
    with pytest.raises(TemplateError):
        load_template(bad)


def test_template_fields_validated():
    base = load_template("hook_can_canh").model_dump()
    for path, value in [(("body", "fit"), "stretch"), (("body", "transition"), "spin"),
                        (("hook", "max_seconds"), 9), (("price", "at"), "giua")]:
        data = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
        data[path[0]][path[1]] = value
        with pytest.raises(ValueError):
            SalesTemplate.model_validate(data)
    with pytest.raises(ValueError):
        SalesTemplate.model_validate(base | {"la": 1})
