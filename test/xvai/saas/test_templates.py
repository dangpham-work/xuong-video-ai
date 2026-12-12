"""T6.6: mẫu đã lưu (Figma khung 04 "Dùng lại mẫu đã lưu", khung 05 "Lưu thành mẫu")."""

import pytest


@pytest.fixture
def client(shops):
    from app.xvai.saas import routes_templates

    shops.app.include_router(routes_templates.router)
    return shops


def url(c, tail=""):
    return f"/api/app/w/{c.wid}/templates{tail}"


BODY = {"name": "Áo thun hook cận cảnh", "recipe_id": "ban_hang_tu_clip",
        "inputs": {"template_style": "hook_can_canh", "variants": 3, "duration": 30, "voice": "vieneu:Trúc Ly",
                   "cut_silence": True, "product_name": "Áo thun"}}


def test_save_list_delete(client):
    r = client.a.post(url(client.a), json=BODY)
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    rows = client.a.get(url(client.a)).json()["templates"]
    assert [t["id"] for t in rows] == [tid]
    assert rows[0]["recipe_title"] == "Video bán hàng từ clip thật"
    assert rows[0]["inputs"]["variants"] == 3
    assert client.a.delete(url(client.a, f"/{tid}")).status_code == 204
    assert client.a.get(url(client.a)).json()["templates"] == []


def test_drops_unknown_and_file_inputs(client):
    body = {**BODY, "inputs": {**BODY["inputs"], "clips": ["uploads/a.mp4"], "hack": "x"}}
    r = client.a.post(url(client.a), json=body)
    assert r.status_code == 201
    assert set(r.json()["inputs"]) == set(BODY["inputs"])


def test_rejects_bad_body(client):
    assert client.a.post(url(client.a), json={**BODY, "name": " "}).status_code == 422
    assert client.a.post(url(client.a), json={**BODY, "recipe_id": "khong_co"}).status_code == 404
    assert client.a.post(url(client.a), json={**BODY, "inputs": {"product_name": "x" * 5000}}).status_code == 422
    assert client.a.post(url(client.a), json={**BODY, "inputs": {"product_name": {"a": 1}}}).status_code == 422


def test_limit(client, monkeypatch):
    from app.xvai.saas import templates

    monkeypatch.setitem(templates.settings(), "max_templates", 1)
    assert client.a.post(url(client.a), json=BODY).status_code == 201
    assert client.a.post(url(client.a), json=BODY).status_code == 409


def test_isolated_between_shops(client):
    tid = client.a.post(url(client.a), json=BODY).json()["id"]
    assert client.b.get(url(client.b)).json()["templates"] == []
    assert client.b.delete(url(client.b, f"/{tid}")).status_code == 404
