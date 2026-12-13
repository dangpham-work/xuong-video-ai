"""Hồ sơ shop của workspace (Kế hoạch 4, T4.3): /api/app/w/{wid}/shop."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select

from app.xvai.saas import ai_keys, shop_profile
from app.xvai.saas.models import AiKey, Product, ShopProfile
from app.xvai.saas.scope import WorkspaceScope, require_member
from app.xvai.templates import list_templates, load_template

router = APIRouter(prefix="/api/app", tags=["Xưởng: hồ sơ shop"])

NO_LOGO = "Shop chưa có logo"


def _view(scope: WorkspaceScope) -> dict:
    p = scope.db.get(ShopProfile, scope.workspace_id)
    conf = shop_profile.settings()
    return {
        "name": scope.workspace.name,
        "industry": p.industry if p else None,
        "accent_color": p.accent_color if p else None,
        "cta": p.cta if p else None,
        "default_voice": p.default_voice if p else None,
        "default_template": p.default_template if p else None,
        "subtitle_font": p.subtitle_font if p else None,
        "compliance_mode": p.compliance_mode if p else None,
        "has_logo": bool(
            p and p.has_logo and shop_profile.logo_path(scope.jobs_root).is_file()
        ),
        "options": {
            "industries": conf["industries"],
            "templates": [
                {"id": t, "title": load_template(t).title_vi} for t in list_templates()
            ],
            "cta_max": conf["cta_max"],
            "fonts": conf["subtitle_fonts"],
            "compliance_modes": conf["compliance_modes"],
            "logo_max_mb": conf["logo_max_mb"],
        },
    }


def _profile(scope: WorkspaceScope) -> ShopProfile:
    p = scope.db.get(ShopProfile, scope.workspace_id)
    if p is None:
        p = ShopProfile(workspace_id=scope.workspace_id, has_logo=False)
        scope.db.add(p)
    return p


@router.get("/w/{wid}/shop", summary="Hồ sơ shop")
def get_shop(scope: WorkspaceScope = Depends(require_member)):
    return _view(scope)


@router.get("/w/{wid}/setup", summary="Tiến độ màn thiết lập shop (T4.6)")
def get_setup(scope: WorkspaceScope = Depends(require_member)):
    """Mỗi bước xong khi dữ liệu của nó đã lưu, nên thoát giữa chừng thì lần sau vào tiếp đúng bước."""
    db, wid = scope.db, scope.workspace_id
    p = db.get(ShopProfile, wid)
    products = db.scalar(select(func.count(Product.id)).where(Product.workspace_id == wid))
    steps = [{"id": "shop", "done": bool(p and p.industry)},
             {"id": "product", "done": products > 0},
             {"id": "voice", "done": bool(p and p.default_voice)}]
    if ai_keys.plan_uses_own_key(scope.workspace.plan_id):
        steps.append({"id": "ai_key", "done": db.get(AiKey, wid) is not None})
    nxt = next((s["id"] for s in steps if not s["done"]), None)
    return {"steps": steps, "next": nxt, "done": nxt is None}


@router.put(
    "/w/{wid}/shop", summary="Lưu hồ sơ shop (tên, ngành, màu, câu kêu gọi, mặc định)"
)
def put_shop(body: dict, scope: WorkspaceScope = Depends(require_member)):
    clean, errors = shop_profile.clean_fields(body)
    if errors:
        return JSONResponse({"errors": errors}, status_code=422)
    scope.workspace.name = clean.pop("name")
    p = _profile(scope)
    for key, value in clean.items():
        setattr(p, key, value)
    scope.db.commit()
    return _view(scope)


@router.put("/w/{wid}/shop/default-voice", summary="Đặt giọng mặc định của shop (nút \"Dùng giọng này\")")
def put_default_voice(body: dict, scope: WorkspaceScope = Depends(require_member)):
    from app.xvai import voice_clone
    from app.xvai.vi_text import to_nfc

    choice = to_nfc(str(body.get("voice") or "")).strip()[:120]
    if not choice:
        raise HTTPException(422, "Chọn một giọng")
    if error := voice_clone.choice_error(choice, scope.voices_dir):
        raise HTTPException(422, error)
    _profile(scope).default_voice = choice
    scope.db.commit()
    return _view(scope)


@router.put("/w/{wid}/shop/logo", summary="Tải logo shop (PNG, JPG, WEBP)")
def put_logo(
    file: UploadFile = File(...), scope: WorkspaceScope = Depends(require_member)
):
    limit = int(shop_profile.settings()["logo_max_mb"]) * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            413, f"Logo lớn hơn {shop_profile.settings()['logo_max_mb']} MB"
        )
    try:
        shop_profile.save_logo(data, scope.jobs_root)
    except shop_profile.LogoError as err:
        raise HTTPException(422, str(err)) from None
    _profile(scope).has_logo = True
    scope.db.commit()
    return _view(scope)


@router.get("/w/{wid}/shop/logo", summary="Ảnh logo shop")
def get_logo(scope: WorkspaceScope = Depends(require_member)):
    p = scope.db.get(ShopProfile, scope.workspace_id)
    path = shop_profile.logo_path(scope.jobs_root)
    if not (p and p.has_logo and path.is_file()):
        raise HTTPException(404, NO_LOGO)
    return FileResponse(
        path, media_type="image/png", headers={"Cache-Control": "no-store"}
    )


@router.delete("/w/{wid}/shop/logo", status_code=204, summary="Xóa logo shop")
def delete_logo(scope: WorkspaceScope = Depends(require_member)):
    p = scope.db.get(ShopProfile, scope.workspace_id)
    if p is not None:
        p.has_logo = False
        scope.db.commit()
    shop_profile.logo_path(scope.jobs_root).unlink(missing_ok=True)
