"""Khóa AI của khách (Kế hoạch 4, T4.5): /api/app/w/{wid}/ai-key.

Thành viên xem được nhà cung cấp và 4 ký tự cuối; chỉ chủ shop lưu, đổi, xóa khóa (khóa tiêu tiền của chủ shop).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse

from app.xvai.saas import ai_keys
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: khóa AI của shop"])

OWNER_ONLY = "Chỉ chủ shop được đổi khóa AI"
NO_SECRET = "Máy chủ chưa sẵn sàng lưu khóa AI. Hãy báo Xưởng"


def _owner(scope: WorkspaceScope) -> None:
    if scope.role != "owner":
        raise HTTPException(403, OWNER_ONLY)


def _view(scope: WorkspaceScope) -> dict:
    return {"key": ai_keys.view(scope.db, scope.workspace_id),
            "own_ai_key": ai_keys.plan_uses_own_key(scope.workspace.plan_id),
            "providers": ai_keys.providers()}


def _invalid(err: ai_keys.InvalidKey) -> JSONResponse:
    return JSONResponse({"errors": err.fields}, status_code=422)


@router.get("/w/{wid}/ai-key", summary="Khóa AI của shop (chỉ 4 ký tự cuối)")
def get_key(scope: WorkspaceScope = Depends(require_member)):
    return _view(scope)


@router.post("/w/{wid}/ai-key/check", summary="Gọi thử khóa AI, không lưu")
def check_key(body: dict, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    try:
        provider_id, key = ai_keys.clean(body)
    except ai_keys.InvalidKey as err:
        return _invalid(err)
    error = ai_keys.check(provider_id, key)
    return {"ok": error is None, "error": error}


@router.put("/w/{wid}/ai-key", summary="Kiểm tra rồi lưu khóa AI của shop")
def put_key(body: dict, scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    try:
        provider_id, key = ai_keys.clean(body)
    except ai_keys.InvalidKey as err:
        return _invalid(err)
    try:
        ai_keys.encrypt("thu")  # báo sớm nếu máy chủ thiếu khóa gốc, trước khi tốn một lượt gọi của khách
    except ai_keys.KeysUnavailable:
        raise HTTPException(503, NO_SECRET) from None
    if error := ai_keys.check(provider_id, key):
        return JSONResponse({"errors": {"key": f"Khóa chưa dùng được: {error}"}}, status_code=422)
    ai_keys.save(scope.db, scope.workspace_id, provider_id, key)
    scope.db.commit()
    return _view(scope)


@router.delete("/w/{wid}/ai-key", status_code=204, summary="Xóa khóa AI của shop")
def delete_key(scope: WorkspaceScope = Depends(require_member)):
    _owner(scope)
    ai_keys.remove(scope.db, scope.workspace_id)
    scope.db.commit()
    return Response(status_code=204)
