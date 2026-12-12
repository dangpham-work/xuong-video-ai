"""API đối tác `/api/open/v1` (Kế hoạch 5, T5.2): gọi bằng khóa API thay cho cookie.

Mọi lỗi trả về dạng `{"error": {"code", "message", "fields"?}}` (bảng mã lỗi trong Kế hoạch 5).
Mỗi lần gọi đã xác thực được ghi một dòng tóm tắt vào `api_call_logs`, không lưu thân request.
Luật credit giữ như web: tạo job giữ credit, job lỗi được giữ để chạy tiếp, hủy thì hoàn 100%.
"""

from __future__ import annotations

import base64
import json
import time
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import select, tuple_

from app.xvai import api as xvai_api
from app.xvai.pipeline.context import JOB_FILE, JobContext, UnsafePathError, job_busy
from app.xvai.saas import api_keys, credit, idempotency, job_service, webhooks
from app.xvai.saas.models import ApiCallLog, ApiKey, Job, Membership, Workspace
from app.xvai.voice_clone import VOICES_DIR

PREFIX = "/api/open/v1"
_CODE_BY_STATUS = {401: "invalid_api_key", 404: "not_found", 413: "file_too_large", 422: "invalid_input"}


def error(status: int, code: str, message: str, fields: dict | None = None) -> JSONResponse:
    body: dict = {"code": code, "message": message}
    if fields:
        body["fields"] = fields
    return JSONResponse({"error": body}, status_code=status)


def _fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


def _from_http(err: HTTPException) -> JSONResponse:
    if isinstance(err.detail, dict) and "code" in err.detail:
        return error(err.status_code, err.detail["code"], err.detail["message"], err.detail.get("fields"))
    return error(err.status_code, _CODE_BY_STATUS.get(err.status_code, f"http_{err.status_code}"), str(err.detail))


def _from_validation(err: RequestValidationError) -> JSONResponse:
    fields = {str(e["loc"][-1]): e["msg"] for e in err.errors() if e.get("loc")}
    return error(422, "invalid_input", "Dữ liệu gửi lên chưa đúng, xem `fields`.", fields)


class OpenRoute(APIRoute):
    """Đổi lỗi sang dạng của API đối tác và ghi nhật ký gọi. Chỉ áp cho router này, route web giữ nguyên."""

    def get_route_handler(self):
        original = super().get_route_handler()
        path = self.path_format.removeprefix(PREFIX) or "/"

        async def handler(request: Request):
            started = time.monotonic()
            failed = False
            try:
                response = await original(request)
            except HTTPException as err:
                response, failed = _from_http(err), True
            except RequestValidationError as err:
                response, failed = _from_validation(err), True
            _log_call(request, path, response.status_code, started, failed)
            return response

        return handler


def _log_call(request: Request, path: str, status: int, started: float, failed: bool) -> None:
    scope: api_keys.ApiKeyScope | None = getattr(request.state, "api_key_scope", None)
    if scope is None:  # chưa xác thực được thì không biết shop nào: không ghi
        return
    try:
        if failed:
            scope.db.rollback()
        scope.db.add(ApiCallLog(workspace_id=scope.workspace_id, key_id=scope.key_id, method=request.method,
                                path=path[:128], status=status,
                                duration_ms=int((time.monotonic() - started) * 1000)))
        scope.db.commit()
    except Exception as err:  # nhật ký hỏng không được làm hỏng câu trả lời
        scope.db.rollback()
        logger.warning("không ghi được nhật ký gọi API: {}", type(err).__name__)


router = APIRouter(prefix=PREFIX, tags=["API đối tác"], route_class=OpenRoute)
Auth = Depends(api_keys.require_api_key)

NOT_FOUND_JOB = ("job_not_found", "Không có job này.")
NOT_FOUND_RECIPE = ("recipe_not_found", "Không có công thức này, hoặc công thức chưa bán.")


class EstimateRequest(BaseModel):
    recipe_id: str
    inputs: dict = {}


def _root(scope: api_keys.ApiKeyScope) -> Path:
    return xvai_api.JOBS_ROOT / str(scope.workspace_id)


def _job(scope: api_keys.ApiKeyScope, job_id: str) -> Job:
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise _fail(404, *NOT_FOUND_JOB) from None
    job = scope.db.scalar(select(Job).where(Job.id == jid, Job.workspace_id == scope.workspace_id,
                                           Job.deleted_at.is_(None)))
    if job is None:
        raise _fail(404, *NOT_FOUND_JOB)
    return job


def _context(scope: api_keys.ApiKeyScope, job: Job) -> JobContext:
    job_dir = _root(scope) / str(job.id)
    if not (job_dir / JOB_FILE).is_file():
        raise _fail(404, *NOT_FOUND_JOB)
    return JobContext.load(job_dir)


def _price(recipe_id: str) -> dict | None:
    row = credit.price_table()["recipes"].get(recipe_id)
    return {"base": row["base"], "per_extra_30s": row["per_extra_30s"]} if row else None


def _summary(job: Job) -> dict:
    return {"job_id": str(job.id), "recipe_id": job.recipe_id, "status": job_service.PUBLIC_STATUS[job.status],
            "created_at": job.created_at.isoformat(),
            "finished_at": job.finished_at.isoformat() if job.finished_at else None}


@router.get("/balance", summary="Số dư, gói và giới hạn job cùng lúc")
def balance(scope: api_keys.ApiKeyScope = Auth):
    ws = scope.db.get(Workspace, scope.workspace_id)
    return {"balance": credit.balance_of(scope.db, scope.workspace_id), "plan_id": ws.plan_id,
            "plan_expires_at": ws.plan_expires_at.isoformat() if ws.plan_expires_at else None,
            "concurrency": api_keys.settings()["concurrency"]}


@router.get("/recipes", summary="Công thức đang bán và giá credit")
def recipes(scope: api_keys.ApiKeyScope = Auth):
    hidden = job_service.hidden_recipes()
    return {"recipes": [{**r, "credits": _price(r["id"])} for r in xvai_api.list_recipes()["recipes"]
                        if r["id"] not in hidden]}


@router.get("/recipes/{recipe_id}", summary="Ô nhập của một công thức")
def recipe(recipe_id: str, scope: api_keys.ApiKeyScope = Auth):
    try:
        job_service.recipe_on_sale(recipe_id)
    except job_service.RecipeNotFound:
        raise _fail(404, *NOT_FOUND_RECIPE) from None
    return {**xvai_api.get_recipe(recipe_id), "credits": _price(recipe_id)}


@router.post("/jobs/estimate", summary="Ước tính credit")
def estimate(body: EstimateRequest, scope: api_keys.ApiKeyScope = Auth):
    try:
        job_service.recipe_on_sale(body.recipe_id)
        need = credit.estimate(body.recipe_id, body.inputs)
    except (job_service.RecipeNotFound, credit.PriceNotFound):
        raise _fail(404, *NOT_FOUND_RECIPE) from None
    have = credit.balance_of(scope.db, scope.workspace_id)
    return {"credits": need, "balance": have, "enough": have >= need}


def _job_owner(scope: api_keys.ApiKeyScope) -> uuid.UUID:
    """Job ghi tên người tạo khóa; người đó đã rời shop thì ghi tên chủ shop."""
    created_by = scope.db.scalar(select(ApiKey.created_by).where(ApiKey.id == scope.key_id))
    return created_by or scope.db.scalar(select(Membership.user_id).where(
        Membership.workspace_id == scope.workspace_id, Membership.role == "owner").limit(1))


def _limit() -> int:
    c = api_keys.settings()["concurrency"]
    return int(c["running"]) + int(c["queued"])


@router.post("/jobs", status_code=202, summary="Tạo job (multipart: recipe_id, inputs, file hoặc URL, webhook_url)")
async def create_job(request: Request, idempotency_key: str | None = Header(None),
                     scope: api_keys.ApiKeyScope = Auth):
    """Gửi kèm `Idempotency-Key` (tối đa 128 ký tự) để gửi lại an toàn: cùng khóa thì không tạo job thứ hai."""
    form = await request.form()
    webhook_url = str(form.get("webhook_url") or "").strip() or None
    if webhook_url:
        try:
            webhooks.check_url(webhook_url)
        except webhooks.UnsafeUrl as bad:
            raise HTTPException(422, {"code": "invalid_input", "message": "webhook_url không dùng được.",
                                      "fields": {"webhook_url": str(bad)}}) from None
    rid = None
    if idempotency_key is not None:
        try:
            key = idempotency.check_key(idempotency_key)
            got = idempotency.begin(scope.db, scope.workspace_id, key, await idempotency.request_hash(form))
        except idempotency.BadKey:
            raise HTTPException(422, {"code": "invalid_input", "message": "Idempotency-Key không hợp lệ.",
                                      "fields": {"Idempotency-Key": "1–128 ký tự in được, không dấu cách."}}) from None
        except idempotency.Conflict:
            raise _fail(409, "idempotency_conflict",
                        "Idempotency-Key này đã dùng cho một yêu cầu có nội dung khác.") from None
        except idempotency.InProgress:
            raise _fail(409, "idempotency_in_progress",
                        "Yêu cầu đầu với Idempotency-Key này chưa xong, thử lại sau ít giây.") from None
        if isinstance(got, idempotency.Replay):
            return JSONResponse(got.body, status_code=got.status_code, headers={"Idempotent-Replayed": "true"})
        rid = got
    try:
        job_id = await job_service.create(scope.db, scope.workspace_id, _job_owner(scope), form,
                                          _root(scope), _root(scope) / VOICES_DIR, limit=_limit(),
                                          webhook_url=webhook_url, allow_review=False)
    except BaseException as exc:
        if rid is not None:
            idempotency.abandon(scope.db, rid)
        _raise_create_error(exc)
        raise
    body = {"job_id": str(job_id), "status": "queued"}
    if rid is not None:
        idempotency.finish(scope.db, rid, 202, body)
    return JSONResponse(body, status_code=202)


def _raise_create_error(exc: BaseException) -> None:
    if isinstance(exc, job_service.RecipeNotFound):
        raise _fail(404, *NOT_FOUND_RECIPE) from None
    if isinstance(exc, job_service.InvalidInput):
        raise HTTPException(422, {"code": "invalid_input", "message": "Ô nhập chưa đúng, xem `fields`.",
                                  "fields": exc.fields}) from None
    if isinstance(exc, job_service.ConcurrencyLimit):
        c = api_keys.settings()["concurrency"]
        raise _fail(429, "concurrency_limit",
                    f"Shop đang có {exc.active} job chờ hoặc chạy (tối đa {c['running']} chạy, {c['queued']} chờ). "
                    "Đợi bớt job rồi gửi lại; không bị trừ credit.") from None
    if isinstance(exc, credit.InsufficientCredit):
        raise _fail(402, "insufficient_credits",
                    f"Cần {exc.needed} credit, số dư còn {exc.balance}. Hãy nạp thêm.") from None


def _encode_cursor(job: Job) -> str:
    raw = json.dumps([job.created_at.isoformat(), str(job.id)]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        at, jid = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return datetime.fromisoformat(at), uuid.UUID(jid)
    except (ValueError, TypeError):
        raise HTTPException(422, {"code": "invalid_input", "message": "`cursor` không hợp lệ.",
                                  "fields": {"cursor": "Dùng đúng giá trị next_cursor đã nhận."}}) from None


@router.get("/jobs", summary="Các job gần nhất, mới trước")
def list_jobs(cursor: str | None = Query(None), scope: api_keys.ApiKeyScope = Auth):
    size = int(api_keys.settings()["jobs_page_size"])
    q = select(Job).where(Job.workspace_id == scope.workspace_id, Job.deleted_at.is_(None))
    if cursor:
        q = q.where(tuple_(Job.created_at, Job.id) < tuple_(*_decode_cursor(cursor)))
    rows = scope.db.scalars(q.order_by(Job.created_at.desc(), Job.id.desc()).limit(size + 1)).all()
    more = len(rows) > size
    rows = rows[:size]
    return {"jobs": [_summary(j) for j in rows], "next_cursor": _encode_cursor(rows[-1]) if more else None}


@router.get("/jobs/{job_id}", summary="Trạng thái, tiến độ từng trạm và file đầu ra")
def get_job(job_id: str, scope: api_keys.ApiKeyScope = Auth):
    job = _job(scope, job_id)
    ctx = _context(scope, job)
    stations = [{"name": name, "status": st.status, "error": xvai_api._public(st.error, ctx.job_dir)}
                for name, st in ctx.stations.items()]
    files = [{"name": f, "url": f"{PREFIX}/jobs/{job.id}/files/{f}"}
             for f in (ctx.data.get("export") or {}).get("files") or []]
    return {**_summary(job), "stations": stations, "files": files}


@router.post("/jobs/{job_id}/cancel", summary="Hủy job lỗi và hoàn 100% credit")
def cancel_job(job_id: str, scope: api_keys.ApiKeyScope = Auth):
    from app.xvai.saas.routes_jobs import _settled

    job = _job(scope, job_id)
    ctx = _context(scope, job)
    if job.status != "failed" or _settled(scope.db, job) or job_busy(ctx.job_dir):
        raise _fail(409, "job_not_cancellable", "Chỉ hủy được job đang lỗi và chưa quyết toán.")
    credit.settle_job(scope.db, job.id, "system_error", 0)
    scope.db.commit()
    return {"job_id": str(job.id), "status": "failed", "balance": credit.balance_of(scope.db, scope.workspace_id)}


@router.get("/jobs/{job_id}/files/{name}", summary="Tải file đầu ra")
def get_file(job_id: str, name: str, scope: api_keys.ApiKeyScope = Auth):
    ctx = _context(scope, _job(scope, job_id))
    missing = _fail(404, "file_not_found", "Không có file này.")
    if "/" in name or "\\" in name or name.startswith("."):
        raise missing
    try:
        path = ctx.resolve(f"output/{name}")
    except UnsafePathError:
        raise missing from None
    if not path.is_file():
        raise missing
    return FileResponse(path, filename=name)


@router.get("/openapi.json", include_in_schema=False)
def openapi():
    """OpenAPI 3.1 chỉ của API đối tác; không cần khóa."""
    doc = get_openapi(title="Xưởng Video AI: API đối tác", version="1.0.0",
                      routes=[r for r in router.routes if getattr(r, "include_in_schema", True)])
    doc["components"] = {**doc.get("components", {}), "securitySchemes": {
        "bearer": {"type": "http", "scheme": "bearer", "description": "Khóa API dạng xv_live_..."}}}
    doc["security"] = [{"bearer": []}]
    return doc
