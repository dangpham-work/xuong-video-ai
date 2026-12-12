"""Máy chủ MCP của Xưởng (T6.12): POST /mcp.

JSON-RPC 2.0 qua Streamable HTTP, chỉ trả JSON (không mở luồng SSE), không giữ phiên. Viết tay để không
thêm thư viện. Xác thực bằng khóa API như REST (`Authorization: Bearer xv_live_...`), cùng giới hạn job.
Bốn công cụ gọi lại đúng hàm của API đối tác, nên luật (giá, gói, cô lập shop) chỉ nằm một chỗ.
`create_video_job` chỉ nhận link video (ô `video_links`), không nhận file.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import FormData

from app.xvai.saas import api_keys, job_service, routes_open_api
from app.xvai.voice_clone import VOICES_DIR

router = APIRouter(tags=["Xưởng: MCP"])

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "xuong-video-ai", "title": "Xưởng Video AI", "version": "1.0.0"}
INSTRUCTIONS = ("Tạo video bán hàng 9:16 tiếng Việt. Gọi list_recipes để biết công thức và ô nhập, "
                "create_video_job để tạo (chỉ link video bạn có quyền dùng), rồi get_job mỗi 5–10 giây tới khi "
                "status là succeeded hoặc failed. File video tải bằng đường dẫn trong `files` kèm cùng khóa API.")

TOOLS = [
    {"name": "get_balance", "title": "Số dư credit",
     "description": "Số dư credit, gói đang dùng, hạn gói và giới hạn job cùng lúc của shop.",
     "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}},
    {"name": "list_recipes", "title": "Các công thức video",
     "description": "Các công thức video đang bán, giá credit và ô nhập của từng công thức.",
     "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}},
    {"name": "create_video_job", "title": "Tạo video",
     "description": ("Tạo một job làm video. `inputs` là các ô nhập của công thức (xem list_recipes). "
                     "Video nguồn đưa qua ô `video_links` (mỗi dòng một link, video bạn có quyền dùng); "
                     "không gửi được file qua MCP, nên công thức có ô file bắt buộc (vd. ban_hang_tu_clip) báo thiếu ô đó; "
                     "dùng công thức nhận link như cat_livestream. Credit bị giữ ngay, hoàn lại nếu job lỗi do hệ thống."),
     "inputSchema": {"type": "object", "required": ["recipe_id", "inputs"], "properties": {
         "recipe_id": {"type": "string", "description": "Mã công thức, ví dụ ban_hang_tu_clip"},
         "inputs": {"type": "object", "description": "Ô nhập của công thức, ví dụ {\"product_name\": \"Áo thun\", "
                                                     "\"video_links\": \"https://...\"}"}}},
     "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}},
    {"name": "get_job", "title": "Trạng thái video",
     "description": "Trạng thái job, tiến độ từng trạm và đường dẫn file đầu ra khi xong.",
     "inputSchema": {"type": "object", "required": ["job_id"], "properties": {"job_id": {"type": "string"}}},
     "annotations": {"readOnlyHint": True}},
]
TOOL_NAMES = {t["name"] for t in TOOLS}


class ToolError(Exception):
    """Lỗi khi chạy công cụ: trả về cho trợ lý đọc (isError), không phải lỗi giao thức."""


def _ok(id_, result: dict) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": id_, "result": result})


def _err(id_, code: int, message: str) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}})


def _message(err: HTTPException) -> str:
    d = err.detail
    if isinstance(d, dict):
        text = str(d.get("message") or "Có lỗi")
        if fields := d.get("fields"):
            text += " " + "; ".join(f"{k}: {v}" for k, v in fields.items())
        return text
    return str(d)


async def _create(scope: api_keys.ApiKeyScope, args: dict) -> dict:
    recipe_id, inputs = args.get("recipe_id"), args.get("inputs")
    if not isinstance(recipe_id, str) or not isinstance(inputs, dict):
        raise ToolError("Cần recipe_id (chuỗi) và inputs (object).")
    form = FormData([("recipe_id", recipe_id), ("inputs", json.dumps(inputs, ensure_ascii=False))])
    root = routes_open_api._root(scope)
    try:
        job_id = await job_service.create(scope.db, scope.workspace_id, routes_open_api._job_owner(scope), form,
                                          root, root / VOICES_DIR, limit=routes_open_api._limit(),
                                          allow_review=False)
    except Exception as exc:  # noqa: BLE001 - đổi lỗi nghiệp vụ thành câu cho trợ lý đọc
        try:
            routes_open_api._raise_create_error(exc)
        except HTTPException as err:
            raise ToolError(_message(err)) from None
        raise
    return {"job_id": str(job_id), "status": "queued"}


async def _call(scope: api_keys.ApiKeyScope, name: str, args: dict) -> Any:
    try:
        if name == "get_balance":
            return routes_open_api.balance(scope)
        if name == "list_recipes":
            return routes_open_api.recipes(scope)
        if name == "get_job":
            return routes_open_api.get_job(str(args.get("job_id") or ""), scope)
        return await _create(scope, args)
    except HTTPException as err:
        raise ToolError(_message(err)) from None


@router.post("/mcp", summary="Máy chủ MCP (JSON-RPC 2.0): get_balance, list_recipes, create_video_job, get_job")
async def mcp(request: Request, scope: api_keys.ApiKeyScope = Depends(api_keys.require_api_key)):
    try:
        msg = json.loads(await request.body())
    except ValueError:
        return _err(None, -32700, "JSON không hợp lệ")
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _err(msg.get("id") if isinstance(msg, dict) else None, -32600, "Yêu cầu JSON-RPC không hợp lệ")
    if "id" not in msg:  # thông báo (notifications/initialized...): không trả lời
        return Response(status_code=202)
    id_, method, params = msg["id"], msg["method"], msg.get("params") or {}
    if not isinstance(params, dict):
        return _err(id_, -32602, "params phải là object")
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return _ok(id_, {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                         "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS})
    if method == "ping":
        return _ok(id_, {})
    if method == "tools/list":
        return _ok(id_, {"tools": TOOLS})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOL_NAMES:
            return _err(id_, -32602, f"Không có công cụ {name}")
        if not isinstance(args, dict):
            return _err(id_, -32602, "arguments phải là object")
        try:
            data = await _call(scope, name, args)
        except ToolError as err:
            return _ok(id_, {"content": [{"type": "text", "text": str(err)}], "isError": True})
        return _ok(id_, {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                         "structuredContent": data, "isError": False})
    return _err(id_, -32601, f"Không hỗ trợ {method}")
