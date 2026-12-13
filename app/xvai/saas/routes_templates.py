"""Mẫu đã lưu của form tạo video (T6.6): /api/app/w/{wid}/templates."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from app.xvai.saas import job_service, templates
from app.xvai.saas.models import FormTemplate
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: mẫu đã lưu"])
NOT_FOUND = "Không có mẫu này"


def _view(t: FormTemplate) -> dict:
    try:
        title = job_service.recipe_on_sale(t.recipe_id).title
    except job_service.RecipeNotFound:
        title = t.recipe_id
    return {"id": str(t.id), "name": t.name, "recipe_id": t.recipe_id, "recipe_title": title,
            "inputs": dict(t.inputs), "created_at": t.created_at.isoformat()}


@router.get("/w/{wid}/templates", summary="Mẫu đã lưu của shop")
def list_templates(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(FormTemplate).where(FormTemplate.workspace_id == scope.workspace_id)
                            .order_by(FormTemplate.created_at.desc())).all()
    return {"templates": [_view(t) for t in rows if t.recipe_id not in job_service.hidden_recipes()]}


@router.post("/w/{wid}/templates", status_code=201, summary="Lưu thiết lập form thành mẫu (không lưu file)")
def create_template(body: dict = Body(...), scope: WorkspaceScope = Depends(require_member)):
    try:
        recipe = job_service.recipe_on_sale(str(body.get("recipe_id") or ""))
    except job_service.RecipeNotFound:
        raise HTTPException(404, "Không có công thức này") from None
    name, inputs, errors = templates.clean(recipe, body.get("name"), body.get("inputs"))
    if errors:
        return JSONResponse({"errors": errors, "detail": next(iter(errors.values()))}, status_code=422)
    count = scope.db.scalar(select(func.count(FormTemplate.id)).where(FormTemplate.workspace_id == scope.workspace_id))
    limit = int(templates.settings()["max_templates"])
    if count >= limit:
        raise HTTPException(409, f"Shop đã có {count} mẫu, tối đa {limit}. Xóa bớt mẫu cũ.")
    t = FormTemplate(workspace_id=scope.workspace_id, name=name, recipe_id=recipe.id, inputs=inputs)
    scope.db.add(t)
    scope.db.commit()
    return _view(t)


@router.delete("/w/{wid}/templates/{template_id}", status_code=204, summary="Xóa mẫu")
def delete_template(template_id: str, scope: WorkspaceScope = Depends(require_member)):
    try:
        tid = uuid.UUID(template_id)
    except ValueError:
        raise HTTPException(404, NOT_FOUND) from None
    t = scope.db.scalar(select(FormTemplate).where(FormTemplate.id == tid,
                                                   FormTemplate.workspace_id == scope.workspace_id))
    if t is None:
        raise HTTPException(404, NOT_FOUND)
    scope.db.delete(t)
    scope.db.commit()
