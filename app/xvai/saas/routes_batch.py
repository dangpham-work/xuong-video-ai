"""Sản xuất hàng loạt (T6.7): /api/app/w/{wid}/batch."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException

from app.xvai.saas import batch, credit, plans
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: hàng loạt"])


def _parse(body: dict) -> tuple[dict, list[dict]]:
    common = body.get("common") if isinstance(body.get("common"), dict) else {}
    try:
        return common, batch.check_items(body.get("items"))
    except batch.BatchError as err:
        raise HTTPException(422, str(err)) from None


@router.post("/w/{wid}/batch/estimate", summary="Ước tính credit cho cả lượt hàng loạt")
def estimate(body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    common, items = _parse(body)
    need = batch.estimate(common, items)
    balance = credit.balance_of(scope.db, scope.workspace_id)
    videos = sum(int(common.get("variants") or 3) for _ in items)
    return {"credits": need, "videos": videos, "balance": balance, "enough": balance >= need}


@router.post("/w/{wid}/batch", summary="Tạo một video cho mỗi sản phẩm đã chọn")
async def run(body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    if reason := plans.blocked_reason(scope.workspace):
        raise HTTPException(402, reason)
    common, items = _parse(body)
    results = await batch.run(scope.db, scope.workspace_id, scope.user.id, common, items,
                              scope.jobs_root, scope.voices_dir)
    return {"results": results, "balance": credit.balance_of(scope.db, scope.workspace_id)}
