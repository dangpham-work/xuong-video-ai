"""T6.9: thành viên và vai trò, lời mời qua email, phông phụ đề, chế độ từ khóa mặc định (Figma khung 12)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.saas.models import Invite, Membership, ShopProfile


@pytest.fixture
def client(shops, monkeypatch, tmp_path):
    from app.xvai.saas import routes_members, routes_shop, routes_templates

    monkeypatch.setenv("XVAI_MAIL_DIR", str(tmp_path / "mail"))
    shops.mail = tmp_path / "mail"
    for r in (routes_members.router, routes_shop.router, routes_templates.router):
        shops.app.include_router(r)
    return shops


def last_token(c) -> str:
    mails = sorted(c.mail.glob("*.txt"), key=lambda p: p.stat().st_mtime)
    body = mails[-1].read_text("utf-8")
    return body.split("#ma=")[1].split()[0]


def invite(c, email, role="member"):
    r = c.a.post(f"/api/app/w/{c.a.wid}/invites", json={"email": email, "role": role})
    assert r.status_code == 201, r.text
    return r.json()


def join(c, email, role="member"):
    """Người mới đăng ký bằng đúng email rồi nhận lời mời của shop A."""
    invite(c, email, role)
    token = last_token(c)
    new = c.new_client()
    r = new.post("/api/app/auth/register", json={"email": email, "password": "matkhau-dai-du"})
    assert r.status_code == 201
    r = new.post("/api/app/invites/accept", json={"token": token})
    assert r.status_code == 200, r.text
    assert r.json()["workspace_id"] == c.a.wid
    return new


def test_invite_flow(client, db):
    body = invite(client, "Lan@Vidu.vn", "viewer")
    assert body["email"] == "lan@vidu.vn" and body["role"] == "viewer"
    lan = join(client, "lan2@vidu.vn")
    members = client.a.get(f"/api/app/w/{client.a.wid}/members").json()
    roles = {m["email"]: m["role"] for m in members["members"]}
    assert roles == {"a@vidu.vn": "owner", "lan2@vidu.vn": "member"}
    assert [i["email"] for i in members["invites"]] == ["lan@vidu.vn"]
    assert lan.get(f"/api/app/w/{client.a.wid}/members").status_code == 200


def test_token_stored_hashed_and_single_use(client, db):
    invite(client, "x@vidu.vn")
    token = last_token(client)
    row = db.scalar(select(Invite).where(Invite.email == "x@vidu.vn"))
    assert token not in row.token_hash
    new = client.new_client()
    new.post("/api/app/auth/register", json={"email": "x@vidu.vn", "password": "matkhau-dai-du"})
    assert new.post("/api/app/invites/accept", json={"token": token}).status_code == 200
    assert new.post("/api/app/invites/accept", json={"token": token}).status_code == 404


def test_accept_needs_matching_email(client):
    invite(client, "dung@vidu.vn")
    token = last_token(client)
    r = client.b.post("/api/app/invites/accept", json={"token": token})
    assert r.status_code == 403


def test_expired_invite(client, db):
    invite(client, "het@vidu.vn")
    token = last_token(client)
    db.scalar(select(Invite).where(Invite.email == "het@vidu.vn")).expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.flush()
    new = client.new_client()
    new.post("/api/app/auth/register", json={"email": "het@vidu.vn", "password": "matkhau-dai-du"})
    assert new.post("/api/app/invites/accept", json={"token": token}).status_code == 404


def test_only_owner_manages_members(client, db):
    lan = join(client, "lan@vidu.vn")
    wid = client.a.wid
    assert lan.post(f"/api/app/w/{wid}/invites", json={"email": "z@vidu.vn", "role": "member"}).status_code == 403
    me = str(db.scalar(select(Membership.user_id).where(Membership.role == "owner",
                                                       Membership.workspace_id == uuid.UUID(wid))))
    assert lan.delete(f"/api/app/w/{wid}/members/{me}").status_code == 403
    assert client.a.post(f"/api/app/w/{wid}/invites", json={"email": "bad", "role": "member"}).status_code == 422
    assert client.a.post(f"/api/app/w/{wid}/invites", json={"email": "q@vidu.vn", "role": "owner"}).status_code == 422


def test_owner_changes_role_and_removes(client, db):
    lan = join(client, "lan@vidu.vn")
    wid = client.a.wid
    uid = next(m["user_id"] for m in client.a.get(f"/api/app/w/{wid}/members").json()["members"]
               if m["email"] == "lan@vidu.vn")
    assert client.a.patch(f"/api/app/w/{wid}/members/{uid}", json={"role": "viewer"}).status_code == 200
    assert db.scalar(select(Membership.role).where(Membership.user_id == uuid.UUID(uid),
                                                   Membership.workspace_id == uuid.UUID(wid))) == "viewer"
    assert client.a.delete(f"/api/app/w/{wid}/members/{uid}").status_code == 204
    assert lan.get(f"/api/app/w/{wid}/members").status_code == 404


def test_owner_cannot_demote_or_remove_self(client):
    wid = client.a.wid
    me = next(m["user_id"] for m in client.a.get(f"/api/app/w/{wid}/members").json()["members"])
    assert client.a.patch(f"/api/app/w/{wid}/members/{me}", json={"role": "member"}).status_code == 409
    assert client.a.delete(f"/api/app/w/{wid}/members/{me}").status_code == 409


def test_viewer_is_read_only(client):
    viewer = join(client, "xem@vidu.vn", "viewer")
    wid = client.a.wid
    assert viewer.get(f"/api/app/w/{wid}/jobs").status_code == 200
    assert viewer.get(f"/api/app/w/{wid}/shop").status_code == 200
    r = viewer.post(f"/api/app/w/{wid}/templates", json={"name": "x", "recipe_id": "ban_hang_tu_clip", "inputs": {}})
    assert r.status_code == 403
    assert "chỉ xem" in r.json()["detail"]
    assert viewer.put(f"/api/app/w/{wid}/shop", json={"name": "X"}).status_code == 403
    assert viewer.post(f"/api/app/w/{wid}/jobs", data={"recipe_id": "ban_hang_tu_clip"}).status_code == 403


def test_revoke_invite(client, db):
    inv = invite(client, "bo@vidu.vn")
    token = last_token(client)
    assert client.a.delete(f"/api/app/w/{client.a.wid}/invites/{inv['id']}").status_code == 204
    new = client.new_client()
    new.post("/api/app/auth/register", json={"email": "bo@vidu.vn", "password": "matkhau-dai-du"})
    assert new.post("/api/app/invites/accept", json={"token": token}).status_code == 404


def test_member_limit(client, monkeypatch):
    from app.xvai.saas import members

    monkeypatch.setitem(members.settings(), "max_members", 1)
    r = client.a.post(f"/api/app/w/{client.a.wid}/invites", json={"email": "n@vidu.vn", "role": "member"})
    assert r.status_code == 409


# --- Phông phụ đề và chế độ từ khóa ---

def test_shop_font_and_compliance(client, db):
    wid = client.a.wid
    r = client.a.put(f"/api/app/w/{wid}/shop", json={"name": "Shop A", "subtitle_font": "Charm",
                                                       "compliance_mode": "canh_bao"})
    assert r.status_code == 200, r.text
    assert r.json()["subtitle_font"] == "Charm" and r.json()["compliance_mode"] == "canh_bao"
    assert "Be Vietnam Pro" in r.json()["options"]["fonts"]
    p = db.get(ShopProfile, uuid.UUID(wid))
    assert p.subtitle_font == "Charm"
    bad = client.a.put(f"/api/app/w/{wid}/shop", json={"name": "Shop A", "subtitle_font": "UTM Kabel KT"})
    assert bad.status_code == 422 and "subtitle_font" in bad.json()["errors"]
    bad = client.a.put(f"/api/app/w/{wid}/shop", json={"name": "Shop A", "compliance_mode": "bo_qua"})
    assert bad.status_code == 422


def test_font_reaches_subtitles(tmp_path):
    from app.xvai.pipeline.timeline import Brand
    from app.xvai.render import ass
    from app.xvai.stations import shop_brand

    brand, notes = shop_brand.timeline_brand({"font": "Charm"}, tmp_path)
    assert brand == {"font": "Charm"} and notes == []
    brand, notes = shop_brand.timeline_brand({"font": "Arial"}, tmp_path)
    assert brand is None and notes
    conf = ass._branded(ass.load_styles(ass.STYLES_PATH), type("T", (), {"brand": Brand(font="Charm")})())
    assert conf["font"] == "Charm"
