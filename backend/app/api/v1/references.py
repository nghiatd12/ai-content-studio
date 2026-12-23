from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_video_analysis_provider_dep
from app.core.storage import resolve_storage_path
from app.db.session import get_db
from app.models import Asset
from app.providers.base import VideoAnalysisProvider
from app.schemas.reference import (
    AnalyzeReferenceRequest,
    ApproveInsightsRequest,
    ManualTranscriptRequest,
    ReferenceUrlCreateRequest,
    ReferenceVideoDetailResponse,
    ReferenceVideoListItem,
    VideoAnalysisResponse,
)
from app.services import reference_service
from app.services.media_service import MediaProcessingError

router = APIRouter(tags=["Video Reference Lab"])


def _require_reference(db: Session, ref_id: str):
    ref = reference_service.get_reference_or_none(db, ref_id)
    if not ref:
        raise HTTPException(status_code=404, detail="Không tìm thấy video tham khảo yêu cầu.")
    return ref


@router.get("/references", response_model=list[ReferenceVideoListItem])
def api_list_references(db: Session = Depends(get_db)) -> list[ReferenceVideoListItem]:
    return reference_service.list_reference_videos(db)


@router.post("/references/urls", response_model=ReferenceVideoDetailResponse, status_code=status.HTTP_201_CREATED)
def api_ingest_reference_url(
    payload: ReferenceUrlCreateRequest,
    db: Session = Depends(get_db),
) -> ReferenceVideoDetailResponse:
    try:
        return reference_service.ingest_reference_url(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/references/uploads", response_model=ReferenceVideoDetailResponse, status_code=status.HTTP_201_CREATED)
def api_upload_reference_video(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    rights_note: str | None = Form(default=None),
    reference_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ReferenceVideoDetailResponse:
    try:
        return reference_service.upload_reference_video(
            db,
            file,
            title=title,
            rights_note=rights_note,
            reference_id=reference_id,
        )
    except (ValueError, MediaProcessingError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/references/{ref_id}", response_model=ReferenceVideoDetailResponse)
def api_get_reference(
    ref_id: str,
    db: Session = Depends(get_db),
) -> ReferenceVideoDetailResponse:
    ref = _require_reference(db, ref_id)
    return reference_service.serialize_reference_detail(db, ref)


@router.delete("/references/{ref_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_reference(
    ref_id: str,
    db: Session = Depends(get_db),
) -> None:
    ref = _require_reference(db, ref_id)
    reference_service.delete_reference_video(db, ref)


@router.post("/references/{ref_id}/transcript", response_model=ReferenceVideoDetailResponse)
def api_save_manual_transcript(
    ref_id: str,
    payload: ManualTranscriptRequest,
    db: Session = Depends(get_db),
) -> ReferenceVideoDetailResponse:
    ref = _require_reference(db, ref_id)
    return reference_service.save_manual_transcript(db, ref, payload)


@router.post("/references/{ref_id}/analyze")
def api_analyze_reference(
    ref_id: str,
    payload: AnalyzeReferenceRequest | None = None,
    db: Session = Depends(get_db),
    video_provider: VideoAnalysisProvider = Depends(get_video_analysis_provider_dep),
) -> dict[str, object]:
    ref = _require_reference(db, ref_id)
    try:
        return reference_service.trigger_reference_analysis(
            db,
            ref,
            payload or AnalyzeReferenceRequest(),
            video_provider=video_provider,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/references/{ref_id}/analysis", response_model=VideoAnalysisResponse)
def api_get_reference_analysis(
    ref_id: str,
    db: Session = Depends(get_db),
) -> VideoAnalysisResponse:
    ref = _require_reference(db, ref_id)
    if not ref.analyses:
        raise HTTPException(status_code=404, detail="Video tham khảo này chưa có báo cáo phân tích.")
    return reference_service.serialize_analysis(ref.analyses[0])


@router.get("/references/{ref_id}/timeline")
def api_get_reference_timeline(
    ref_id: str,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    ref = _require_reference(db, ref_id)
    detail = reference_service.serialize_reference_detail(db, ref)
    return {
        "reference_video_id": ref.id,
        "duration_ms": ref.duration_ms,
        "keyframes": [k.model_dump(mode="json") for k in detail.keyframes],
        "segments": (
            [s.model_dump(mode="json") for s in detail.latest_analysis.segments]
            if detail.latest_analysis
            else []
        ),
    }


@router.post("/references/{ref_id}/approve-insights", response_model=VideoAnalysisResponse)
def api_approve_reference_insights(
    ref_id: str,
    payload: ApproveInsightsRequest,
    db: Session = Depends(get_db),
) -> VideoAnalysisResponse:
    ref = _require_reference(db, ref_id)
    try:
        return reference_service.approve_reference_insights(db, ref, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/assets/{asset_id}")
def api_serve_local_asset(asset_id: str, db: Session = Depends(get_db)) -> FileResponse:
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp tài nguyên.")
    try:
        file_path = resolve_storage_path(asset.relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Tệp tài nguyên không còn tồn tại trên ổ đĩa.")
    return FileResponse(path=file_path, media_type=asset.mime_type)
