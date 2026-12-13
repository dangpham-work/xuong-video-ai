"""T6.12: máy chủ MCP /mcp (JSON-RPC 2.0, Streamable HTTP trả JSON, không giữ phiên)."""

import json

import pytest


@pytest.fixture
def mcp(api):
    from app.xvai.saas import routes_mcp

    api.app.include_router(routes_mcp.router)
    return api


def rpc(client, method, params=None, id_=1):
    body = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
    if id_ is not None:
        body["id"] = id_
    return client.post("/mcp", json=body, headers={"Accept": "application/json, text/event-stream"})


def tool(client, name, arguments=None):
    r = rpc(client, "tools/call", {"name": name, "arguments": arguments or {}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def test_initialize(mcp):
    r = rpc(mcp.key_a, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "thu", "version": "1"}})
    assert r.status_code == 200
    res = r.json()["result"]
    assert res["protocolVersion"] == "2025-06-18"
    assert "tools" in res["capabilities"] and res["serverInfo"]["name"]


def test_unknown_protocol_version_gets_latest(mcp):
    res = rpc(mcp.key_a, "initialize", {"protocolVersion": "1999-01-01"}).json()["result"]
    assert res["protocolVersion"] == "2025-06-18"


def test_notification_is_accepted_without_body(mcp):
    r = rpc(mcp.key_a, "notifications/initialized", id_=None)
    assert r.status_code == 202 and r.content == b""


def test_tools_list(mcp):
    tools = rpc(mcp.key_a, "tools/list").json()["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names == {"get_balance", "list_recipes", "create_video_job", "get_job"}
    create = next(t for t in tools if t["name"] == "create_video_job")
    assert create["inputSchema"]["required"] == ["recipe_id", "inputs"]


def test_get_balance_and_recipes(mcp):
    res = tool(mcp.key_a, "get_balance")
    assert res["isError"] is False
    assert res["structuredContent"]["balance"] == 1000
    assert json.loads(res["content"][0]["text"])["balance"] == 1000
    recipes = tool(mcp.key_a, "list_recipes")["structuredContent"]["recipes"]
    assert any(r["id"] == "ban_hang_tu_clip" for r in recipes)


def test_create_job_from_link_and_get(mcp):
    res = tool(mcp.key_a, "create_video_job", {"recipe_id": "cat_livestream", "inputs": {
        "video_links": "https://example.com/v.mp4", "variants": 2}})
    assert res["isError"] is False, res
    job_id = res["structuredContent"]["job_id"]
    got = tool(mcp.key_a, "get_job", {"job_id": job_id})["structuredContent"]
    assert got["job_id"] == job_id and got["status"] == "queued"
    other = tool(mcp.key_b, "get_job", {"job_id": job_id})
    assert other["isError"] is True and "Không có job" in other["content"][0]["text"]


def test_create_job_errors_are_tool_errors(mcp):
    res = tool(mcp.key_a, "create_video_job", {"recipe_id": "khong_co", "inputs": {}})
    assert res["isError"] is True
    res = tool(mcp.key_a, "create_video_job", {"recipe_id": "ban_hang_tu_clip", "inputs": {"product_name": "A"}})
    assert res["isError"] is True and "clips" in res["content"][0]["text"]  # công thức này bắt buộc file
    res = tool(mcp.key_a, "create_video_job", {"recipe_id": "ban_hang_tu_clip", "inputs": "khong-phai-object"})
    assert res["isError"] is True


def test_protocol_errors(mcp):
    assert rpc(mcp.key_a, "khong/co").json()["error"]["code"] == -32601
    r = rpc(mcp.key_a, "tools/call", {"name": "xoa_het", "arguments": {}})
    assert r.json()["error"]["code"] == -32602
    bad = mcp.key_a.post("/mcp", content=b"{khong json", headers={"Content-Type": "application/json"})
    assert bad.json()["error"]["code"] == -32700
    batch = mcp.key_a.post("/mcp", json=[{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}])
    assert batch.json()["error"]["code"] == -32600


def test_needs_api_key(mcp):
    from fastapi.testclient import TestClient

    r = TestClient(mcp.app).post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401


def test_get_not_allowed(mcp):
    assert mcp.key_a.get("/mcp").status_code == 405
