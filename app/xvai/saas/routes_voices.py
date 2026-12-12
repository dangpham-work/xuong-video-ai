"""Giọng đọc của workspace: giọng có sẵn và giọng riêng nhân bản (T3.10)."""

from __future__ import annotations

import shutil
import tempfile
import unicodedata
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select

from app.xvai import vieneu_tts, voice_clone
from app.xvai.saas import voice_preview
from app.xvai.saas.models import Voice, Workspace
from app.xvai.saas.scope import WorkspaceScope, parse_uuid, require_member

router = APIRouter(prefix="/api/app", tags=["Xưởng: giọng đọc"])


def _view(v: Voice) -> dict:
    return {"id": str(v.id), "value": f"{voice_clone.PREFIX}{v.id}", "name": v.name,
            "created_at": v.created_at.isoformat()}


@router.get("/w/{wid}/voices", summary="Giọng có sẵn và giọng riêng của shop")
def list_voices(scope: WorkspaceScope = Depends(require_member)):
    rows = scope.db.scalars(select(Voice).where(Voice.workspace_id == scope.workspace_id)
                            .order_by(Voice.created_at)).all()
    return {"builtin": [voice_preview.describe(v) for v in vieneu_tts.get_voices()],
            "own": [_view(v) for v in rows], "consent_text": voice_clone.settings()["consent_text"],
            "sample_text": voice_preview.settings()["sample_text"]}


class PreviewRequest(BaseModel):
    voice: str
    text: str
    speed: float = 1.0


@router.post("/w/{wid}/voices/preview", summary="Nghe thử giọng đọc một câu ngắn (MP3, không trừ credit)")
def preview_voice(body: PreviewRequest, scope: WorkspaceScope = Depends(require_member)):
    try:
        audio = voice_preview.synthesize(str(scope.workspace_id), body.voice, body.text, body.speed, scope.voices_dir)
    except voice_preview.PreviewError as err:
        raise HTTPException(err.status, err.message) from None
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@router.post("/w/{wid}/voices", status_code=201, summary="Thêm giọng riêng từ đoạn ghi âm có câu đồng ý")
def add_voice(name: str = Form(...), consent: bool = Form(False), file: UploadFile = File(...),
              scope: WorkspaceScope = Depends(require_member)):
    conf = voice_clone.settings()
    name = unicodedata.normalize("NFC", name).strip()[:60]
    if not name:
        raise HTTPException(422, "Hãy đặt tên cho giọng")
    if not consent:
        raise HTTPException(422, "Cần người có giọng đồng ý trước khi tạo giọng riêng")
    # Khóa dòng workspace để hai lần gửi cùng lúc không vượt giới hạn.
    scope.db.execute(select(Workspace.id).where(Workspace.id == scope.workspace_id).with_for_update())
    count = scope.db.scalar(select(func.count()).select_from(Voice).where(Voice.workspace_id == scope.workspace_id))
    if count >= conf["max_per_workspace"]:
        raise HTTPException(409, f"Mỗi shop có tối đa {conf['max_per_workspace']} giọng riêng")
    limit = int(conf["max_upload_mb"]) * 1024 * 1024
    with tempfile.TemporaryDirectory(prefix="xvai_voice_") as tmp:
        raw, wav = Path(tmp) / "goc", Path(tmp) / "mau.wav"
        data = file.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"File ghi âm lớn hơn {conf['max_upload_mb']} MB")
        raw.write_bytes(data)
        try:
            voice_clone.convert_sample(raw, wav)
            heard = voice_clone.check_consent(wav)
        except voice_clone.SampleError as err:
            raise HTTPException(422, str(err)) from None
        except voice_clone.CheckUnavailable:
            raise HTTPException(503, "Máy chủ chưa kiểm được lời đồng ý, hãy thử lại sau") from None
        row = Voice(id=uuid.uuid4(), workspace_id=scope.workspace_id, user_id=scope.user.id, name=name,
                    consent_heard=heard[:1000])
        scope.db.add(row)
        scope.db.flush()
        scope.voices_dir.mkdir(parents=True, exist_ok=True)
        target = scope.voices_dir / f"{row.id}.wav"
        shutil.copyfile(wav, target)
    try:
        scope.db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return _view(row)


@router.delete("/w/{wid}/voices/{voice_id}", status_code=204, summary="Xóa giọng riêng và đoạn ghi âm")
def delete_voice(voice_id: str, scope: WorkspaceScope = Depends(require_member)):
    vid = parse_uuid(voice_id, voice_clone.NOT_FOUND)
    row = scope.db.scalar(select(Voice).where(Voice.id == vid, Voice.workspace_id == scope.workspace_id))
    if row is None:
        raise HTTPException(404, voice_clone.NOT_FOUND)
    (scope.voices_dir / f"{vid}.wav").unlink(missing_ok=True)
    scope.db.delete(row)
    scope.db.commit()
