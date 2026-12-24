from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.providers.local_vietnamese_tts import get_tts_sidecar_manager
from app.schemas.voice_studio import (
    LocalTTSSynthesizeRequest,
    PronunciationReviewRequest,
    VoiceStudioWorkspaceOut,
    VoiceTrackOut,
    VoiceTrackProcessRequest,
)
from app.services import voice_studio_service

router = APIRouter(prefix="/voice-studio", tags=["Vietnamese Local Voice Studio"])


@router.get("/health")
def sidecar_health() -> dict:
    return get_tts_sidecar_manager().health()


@router.post("/jobs/{job_id}/cancel")
def cancel_sidecar_job(job_id: str) -> dict:
    cancelled = get_tts_sidecar_manager().cancel_job(job_id)
    return {"job_id": job_id, "cancelled": cancelled}


@router.get("/projects/{project_id}/workspace", response_model=VoiceStudioWorkspaceOut)
def get_workspace(project_id: str, db: Session = Depends(get_db)) -> VoiceStudioWorkspaceOut:
    return voice_studio_service.get_voice_studio_workspace(db, project_id)


@router.post("/projects/{project_id}/synthesize", response_model=VoiceTrackOut)
def synthesize_vietnamese_narration(
    project_id: str,
    payload: LocalTTSSynthesizeRequest,
    db: Session = Depends(get_db),
) -> VoiceTrackOut:
    return voice_studio_service.synthesize_local_vietnamese_voice(db, project_id, payload)


@router.post("/tracks/{track_id}/process", response_model=VoiceTrackOut)
def process_track(
    track_id: str,
    payload: VoiceTrackProcessRequest,
    db: Session = Depends(get_db),
) -> VoiceTrackOut:
    return voice_studio_service.process_voice_track(db, track_id, payload)


@router.post("/tracks/{track_id}/qa", response_model=VoiceTrackOut)
def run_track_qa(
    track_id: str,
    payload: PronunciationReviewRequest | None = None,
    db: Session = Depends(get_db),
) -> VoiceTrackOut:
    return voice_studio_service.update_track_audio_qa_and_review(db, track_id, payload)


@router.get("/tracks/{track_id}/audacity-handoff")
def audacity_handoff(track_id: str, db: Session = Depends(get_db)) -> dict:
    return voice_studio_service.get_audacity_handoff_info(db, track_id)
