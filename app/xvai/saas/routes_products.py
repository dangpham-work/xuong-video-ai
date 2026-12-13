"""Danh sách sản phẩm của workspace (Kế hoạch 4, T4.4): /api/app/w/{wid}/products."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select

from app.xvai.saas import products
from app.xvai.saas.models import Product
from app.xvai.saas.scope import WorkspaceScope, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: sản phẩm"])

NO_IMAGE = "Không có ảnh này"


def _view(p: Product) -> dict:
    return {"id": str(p.id), "name": p.name, "price": p.price, "highlights": p.highlights,
            "images": list(p.images), "updated_at": p.updated_at.isoformat() if p.updated_at else None}


def _limits() -> dict:
    conf = products.settings()
    return {k: conf[k] for k in ("max_products", "name_max", "price_max", "highlights_max",
                                 "max_images", "image_max_mb")}


def _get(scope: WorkspaceScope, product_id: str) -> Product:
    try:
        return products.get(scope.db, scope.workspace_id, product_id)
    except products.ProductNotFound:
        raise HTTPException(404, products.NOT_FOUND) from None


@router.get("/w/{wid}/products", summary="Danh sách sản phẩm của shop")
def list_products(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(Product).where(Product.workspace_id == scope.workspace_id)
                            .order_by(Product.created_at.desc(), Product.id)).all()
    conf = products.settings()
    return {"products": [_view(p) for p in rows], "limits": _limits(),
            "fill": {"text_fields": conf["text_fields"], "image_fields": conf["image_fields"]}}


@router.post("/w/{wid}/products", status_code=201, summary="Thêm sản phẩm (tên, giá, điểm nổi bật)")
def create_product(body: dict, scope: WorkspaceScope = Depends(require_member)):
    clean, errors = products.clean_fields(body)
    if errors:
        return JSONResponse({"errors": errors}, status_code=422)
    count = scope.db.scalar(select(func.count(Product.id)).where(Product.workspace_id == scope.workspace_id))
    if count >= products.settings()["max_products"]:
        raise HTTPException(409, f"Shop đã có {count} sản phẩm, tối đa {products.settings()['max_products']}")
    p = Product(workspace_id=scope.workspace_id, images=[], **clean)
    scope.db.add(p)
    scope.db.commit()
    return _view(p)


@router.post("/w/{wid}/products/import", summary="Nhập sản phẩm từ file CSV (UTF-8) hoặc Excel (.xlsx)")
async def import_products(file: UploadFile = File(...), scope: WorkspaceScope = Depends(require_member)):
    from app.xvai.saas import batch

    data = await file.read(int(float(batch.settings()["import_max_mb"]) * 1024 * 1024) + 1)
    try:
        rows = batch.parse_rows(file.filename or "", data)
        existing = scope.db.scalar(select(func.count(Product.id)).where(Product.workspace_id == scope.workspace_id))
        result = batch.import_products(scope.db, scope.workspace_id, rows, existing)
    except batch.BatchError as err:
        raise HTTPException(422, str(err)) from None
    scope.db.commit()
    return result


@router.get("/w/{wid}/products/import-template.csv", summary="File mẫu để nhập sản phẩm")
def import_template(scope: WorkspaceScope = Depends(require_member)):
    from fastapi.responses import Response

    from app.xvai.saas import batch

    return Response(batch.template_csv(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="mau-san-pham.csv"'})


@router.get("/w/{wid}/products/{product_id}", summary="Chi tiết sản phẩm")
def get_product(product_id: str, scope: WorkspaceScope = Depends(require_member)):
    return _view(_get(scope, product_id))


@router.put("/w/{wid}/products/{product_id}", summary="Sửa sản phẩm")
def put_product(product_id: str, body: dict, scope: WorkspaceScope = Depends(require_member)):
    p = _get(scope, product_id)
    clean, errors = products.clean_fields(body)
    if errors:
        return JSONResponse({"errors": errors}, status_code=422)
    for key, value in clean.items():
        setattr(p, key, value)
    scope.db.commit()
    return _view(p)


@router.delete("/w/{wid}/products/{product_id}", status_code=204,
               summary="Xóa sản phẩm (video đã tạo vẫn giữ nguyên)")
def delete_product(product_id: str, scope: WorkspaceScope = Depends(require_member)):
    p = _get(scope, product_id)
    scope.db.delete(p)
    scope.db.commit()
    products.delete_files(scope.jobs_root, p.id)


@router.post("/w/{wid}/products/{product_id}/images", summary="Thêm ảnh sản phẩm (PNG, JPG, WEBP)")
def add_image(product_id: str, file: UploadFile = File(...), scope: WorkspaceScope = Depends(require_member)):
    p = _get(scope, product_id)
    conf = products.settings()
    if len(p.images) >= conf["max_images"]:
        raise HTTPException(409, f"Mỗi sản phẩm tối đa {conf['max_images']} ảnh")
    limit = int(conf["image_max_mb"]) * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Ảnh lớn hơn {conf['image_max_mb']} MB")
    try:
        name = products.save_image(data, scope.jobs_root, p.id)
    except products.ImageError as err:
        raise HTTPException(422, str(err)) from None
    # Khóa dòng rồi đếm lại: hai lần tải song song không ghi đè danh sách ảnh của nhau, không vượt giới hạn.
    scope.db.refresh(p, with_for_update=True)
    if len(p.images) >= conf["max_images"]:
        scope.db.rollback()
        (products.product_dir(scope.jobs_root, p.id) / name).unlink(missing_ok=True)
        raise HTTPException(409, f"Mỗi sản phẩm tối đa {conf['max_images']} ảnh")
    p.images = [*p.images, name]
    scope.db.commit()
    return _view(p)


@router.get("/w/{wid}/products/{product_id}/images/{name}", summary="Ảnh sản phẩm")
def get_image(product_id: str, name: str, scope: WorkspaceScope = Depends(require_member)):
    path = products.image_path(scope.jobs_root, _get(scope, product_id), name)
    if path is None or not path.is_file():
        raise HTTPException(404, NO_IMAGE)
    media = "image/png" if path.suffix == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media, headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/w/{wid}/products/{product_id}/images/{name}", status_code=204, summary="Xóa một ảnh sản phẩm")
def delete_image(product_id: str, name: str, scope: WorkspaceScope = Depends(require_member)):
    p = _get(scope, product_id)
    scope.db.refresh(p, with_for_update=True)
    path = products.image_path(scope.jobs_root, p, name)
    if path is None:
        raise HTTPException(404, NO_IMAGE)
    p.images = [x for x in p.images if x != name]
    scope.db.commit()
    path.unlink(missing_ok=True)
