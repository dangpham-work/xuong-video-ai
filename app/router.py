"""Application configuration - root APIRouter

Defines all FastAPI application endpoints.

Resources:
    1. https://fastapi.tiangolo.com/tutorial/bigger-applications

"""

from fastapi import APIRouter

from app.controllers import ping
from app.controllers.v1 import llm, video
from app.xvai import api as xvai_api
from app.xvai.saas import routes_admin as xvai_admin
from app.xvai.saas import routes_api_keys as xvai_api_keys
from app.xvai.saas import routes_auth as xvai_auth
from app.xvai.saas import routes_events as xvai_events
from app.xvai.saas import routes_jobs as xvai_jobs
from app.xvai.saas import routes_open_api as xvai_open_api
from app.xvai.saas import routes_payments as xvai_payments
from app.xvai.saas import routes_products as xvai_products
from app.xvai.saas import routes_review as xvai_review
from app.xvai.saas import routes_templates as xvai_templates
from app.xvai.saas import routes_batch as xvai_batch
from app.xvai.saas import routes_members as xvai_members
from app.xvai.saas import routes_wallet as xvai_wallet
from app.xvai.saas import routes_mcp as xvai_mcp
from app.xvai.saas import routes_shop as xvai_shop
from app.xvai.saas import routes_ai_keys as xvai_ai_keys
from app.xvai.saas import routes_voices as xvai_voices

root_api_router = APIRouter()
root_api_router.include_router(ping.router)

# v1
root_api_router.include_router(video.router)
root_api_router.include_router(llm.router)
root_api_router.include_router(xvai_api.router)  # Xưởng Video AI
root_api_router.include_router(xvai_auth.router)  # Xưởng GĐ2: tài khoản
root_api_router.include_router(xvai_jobs.router)  # Xưởng GĐ2: workspace và job
root_api_router.include_router(xvai_events.router)  # Xưởng GĐ2: tiến độ SSE
root_api_router.include_router(xvai_admin.router)  # Xưởng GĐ2: quản trị
root_api_router.include_router(xvai_voices.router)  # Xưởng GĐ3: giọng riêng
root_api_router.include_router(xvai_shop.router)  # Xưởng KH4: hồ sơ shop
root_api_router.include_router(xvai_ai_keys.router)  # Xưởng T4.5: khóa AI của shop
root_api_router.include_router(xvai_products.router)  # Xưởng KH4: sản phẩm
root_api_router.include_router(xvai_review.router)  # Xưởng KH6: duyệt kịch bản
root_api_router.include_router(xvai_templates.router)  # Xưởng KH6: mẫu đã lưu
root_api_router.include_router(xvai_batch.router)  # Xưởng KH6: hàng loạt
root_api_router.include_router(xvai_members.router)  # Xưởng KH6: thành viên
root_api_router.include_router(xvai_wallet.router)  # Xưởng KH6: báo cáo ví
root_api_router.include_router(xvai_mcp.router)  # Xưởng KH6: máy chủ MCP
root_api_router.include_router(xvai_payments.router)  # Xưởng GĐ2: nạp credit VietQR
root_api_router.include_router(xvai_api_keys.router)  # Xưởng GĐ5: khóa API, webhook
root_api_router.include_router(xvai_open_api.router)  # Xưởng GĐ5: API đối tác /api/open/v1
