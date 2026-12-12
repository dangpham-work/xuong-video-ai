"""Phạm vi workspace: mọi truy vấn dữ liệu khách đi qua đây (T2.3).

`workspace_id` chỉ lấy từ đường dẫn sau khi đã kiểm người dùng là thành viên, không
bao giờ lấy từ thân request. Không phải thành viên thì trả 404 (không phải 403) để
không lộ là workspace đó có tồn tại.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.xvai import api as xvai_api
from app.xvai.pipeline.context import JOB_FILE, JobContext
from app.xvai.saas.deps import current_user, get_db
from app.xvai.saas.models import Job, Membership, User, Workspace
from app.xvai.voice_clone import VOICES_DIR

NOT_FOUND_WS = "Không có workspace này"
NOT_FOUND_JOB = "Không có job này"
READ_ONLY = "Bạn có quyền chỉ xem và tải trong shop này. Nhờ chủ shop đổi vai trò nếu cần làm video."
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def parse_uuid(value: str, message: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise HTTPException(404, message) from None


@dataclass(frozen=True)
class WorkspaceScope:
    workspace_id: uuid.UUID
    user: User
    role: str
    db: Session

    @property
    def workspace(self) -> Workspace:
        return self.db.get(Workspace, self.workspace_id)

    @property
    def jobs_root(self) -> Path:
        return xvai_api.JOBS_ROOT / str(self.workspace_id)

    @property
    def voices_dir(self) -> Path:
        return self.jobs_root / VOICES_DIR

    def get_job(self, job_id: str) -> Job:
        jid = parse_uuid(job_id, NOT_FOUND_JOB)
        job = self.db.scalar(select(Job).where(Job.id == jid, Job.workspace_id == self.workspace_id,
                                               Job.deleted_at.is_(None)))
        if job is None:
            raise HTTPException(404, NOT_FOUND_JOB)
        return job

    def load_context(self, job: Job) -> JobContext:
        job_dir = self.jobs_root / str(job.id)
        if not (job_dir / JOB_FILE).is_file():
            raise HTTPException(404, NOT_FOUND_JOB)
        return JobContext.load(job_dir)


def require_member(wid: str, request: Request, user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> WorkspaceScope:
    ws_id = parse_uuid(wid, NOT_FOUND_WS)
    role = db.scalar(select(Membership.role).where(Membership.user_id == user.id, Membership.workspace_id == ws_id))
    if role is None:
        raise HTTPException(404, NOT_FOUND_WS)
    if role == "viewer" and request.method not in SAFE_METHODS:
        # T6.9: người chỉ xem không tạo, sửa, xóa, nạp được; chặn ở một chỗ cho mọi route ghi của shop.
        raise HTTPException(403, READ_ONLY)
    return WorkspaceScope(workspace_id=ws_id, user=user, role=role, db=db)
