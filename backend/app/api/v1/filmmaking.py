from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.filmmaking import (
    CaptionBuildRequest,
    CaptionTrackResponse,
    CaptionUpdateRequest,
    ContactSheetResponse,
    DualRenderRequest,
    DualRenderResponse,
    FlatVectorDualAspectRenderRequest,
    FlatVectorDualAspectRenderResponse,
    FlatVectorGenerateRequest,
    FlatVectorStylePresetSaveRequest,
    HardwareProfileResponse,
    RenderQAReportResponse,
    ReusableLibraryItemCreateRequest,
    ReusableLibraryItemResponse,
    ScenePreviewResponse,
    SceneReviewUpdateRequest,
    ShotPlanSpec,
    StoryboardQualityAuditResponse,
    StyleBlueprintApproveRequest,
    StyleBlueprintCreateRequest,
    StyleBlueprintResponse,
    StyleBlueprintUpdateRequest,
    VideoMdResponse,
)
from app.services import (
    caption_engine_service,
    filmmaking_service,
    flat_vector_mv_service,
    remotion_service,
    scene_review_service,
)
from app.models import CaptionTrack, Project
from app.schemas.remotion import MotionCompositionPayload, RemotionCompositionRecordResponse

router = APIRouter(tags=["filmmaking"])


def _handle_error(exc: Exception) -> HTTPException:
    if isinstance(exc, scene_review_service.FinalRenderGateError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.detail)
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


# ==================== 1. Reference Intelligence (VIDEO.md) ====================


@router.post("/references/{reference_id}/video-md", response_model=VideoMdResponse)
def api_generate_video_md(
    reference_id: str,
    db: Session = Depends(get_db),
) -> VideoMdResponse:
    try:
        return filmmaking_service.generate_video_md(db, reference_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 2. Creative Memory (STYLE_BLUEPRINT.md) ====================


@router.get("/style-blueprints", response_model=list[StyleBlueprintResponse])
def api_list_style_blueprints(
    collection_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[StyleBlueprintResponse]:
    return filmmaking_service.list_style_blueprints(db, collection_id=collection_id)


@router.post("/style-blueprints", response_model=StyleBlueprintResponse, status_code=status.HTTP_201_CREATED)
def api_create_style_blueprint(
    payload: StyleBlueprintCreateRequest,
    db: Session = Depends(get_db),
) -> StyleBlueprintResponse:
    try:
        return filmmaking_service.create_style_blueprint(db, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/style-blueprints/{blueprint_id}", response_model=StyleBlueprintResponse)
def api_get_style_blueprint(
    blueprint_id: str,
    db: Session = Depends(get_db),
) -> StyleBlueprintResponse:
    try:
        return filmmaking_service.get_style_blueprint(db, blueprint_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.put("/style-blueprints/{blueprint_id}", response_model=StyleBlueprintResponse)
def api_update_style_blueprint(
    blueprint_id: str,
    payload: StyleBlueprintUpdateRequest,
    db: Session = Depends(get_db),
) -> StyleBlueprintResponse:
    try:
        return filmmaking_service.update_style_blueprint(db, blueprint_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/style-blueprints/{blueprint_id}/approve", response_model=StyleBlueprintResponse)
def api_approve_style_blueprint(
    blueprint_id: str,
    payload: StyleBlueprintApproveRequest,
    db: Session = Depends(get_db),
) -> StyleBlueprintResponse:
    try:
        return filmmaking_service.approve_style_blueprint(db, blueprint_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/style-blueprints/{blueprint_id}/director-context")
def api_retrieve_blueprint_director_context(
    blueprint_id: str,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return filmmaking_service.retrieve_blueprint_context_for_director(db, blueprint_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 3. Shot Director & Reusable Character/Environment Library ====================


@router.put("/projects/{project_id}/storyboard/scenes/{scene_id}/shot-plan")
def api_update_scene_shot_plan(
    project_id: str,
    scene_id: str,
    payload: ShotPlanSpec,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return filmmaking_service.update_scene_shot_plan(db, project_id, scene_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/filmmaking/library", response_model=list[ReusableLibraryItemResponse])
def api_list_reusable_library(
    bible_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ReusableLibraryItemResponse]:
    return filmmaking_service.list_reusable_library(db, bible_type=bible_type)


@router.post(
    "/filmmaking/library",
    response_model=ReusableLibraryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_create_reusable_library_item(
    payload: ReusableLibraryItemCreateRequest,
    db: Session = Depends(get_db),
) -> ReusableLibraryItemResponse:
    try:
        return filmmaking_service.create_reusable_library_item(db, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/filmmaking/library/{library_item_id}/clone",
    response_model=ReusableLibraryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_clone_library_item(
    project_id: str,
    library_item_id: str,
    db: Session = Depends(get_db),
) -> ReusableLibraryItemResponse:
    try:
        return filmmaking_service.clone_library_item_to_project(db, project_id, library_item_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 4. Caption Engine (words.json + captions.ass) ====================


@router.get("/projects/{project_id}/captions", response_model=CaptionTrackResponse | None)
def api_get_project_caption_track(
    project_id: str,
    db: Session = Depends(get_db),
) -> CaptionTrackResponse | None:
    return caption_engine_service.get_project_caption_track(db, project_id)


@router.post("/projects/{project_id}/captions/build", response_model=CaptionTrackResponse, status_code=status.HTTP_201_CREATED)
def api_build_caption_track(
    project_id: str,
    payload: CaptionBuildRequest,
    db: Session = Depends(get_db),
) -> CaptionTrackResponse:
    try:
        return caption_engine_service.build_caption_track(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.put("/projects/{project_id}/captions", response_model=CaptionTrackResponse)
def api_update_caption_track(
    project_id: str,
    payload: CaptionUpdateRequest,
    db: Session = Depends(get_db),
) -> CaptionTrackResponse:
    try:
        return caption_engine_service.update_caption_track(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 5. Hardware Profile, Pre-Render QA & Dual Master Render ====================


@router.get("/filmmaking/hardware-profile", response_model=HardwareProfileResponse)
def api_get_hardware_profile() -> HardwareProfileResponse:
    return caption_engine_service.detect_hardware_profile()


@router.get("/projects/{project_id}/filmmaking/qa-check", response_model=RenderQAReportResponse)
def api_get_project_qa_check(
    project_id: str,
    db: Session = Depends(get_db),
) -> RenderQAReportResponse:
    try:
        proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
        if not proj:
            raise LookupError("Không tìm thấy dự án.")
        rec = remotion_service._get_or_create_motion_record(db, proj)
        comp = MotionCompositionPayload.model_validate(rec.composition_json)
        cap = (
            db.query(CaptionTrack)
            .filter(CaptionTrack.project_id == project_id)
            .order_by(CaptionTrack.updated_at.desc())
            .first()
        )
        return caption_engine_service.run_render_qa_checks(db, proj, comp, cap)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/filmmaking/dual-render",
    response_model=DualRenderResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_execute_dual_render(
    project_id: str,
    payload: DualRenderRequest,
    db: Session = Depends(get_db),
) -> DualRenderResponse:
    try:
        return caption_engine_service.execute_dual_filmmaking_render(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 6. M10.2 Storyboard Quality Audit, Per-Scene Review & Contact Sheet ====================


@router.post(
    "/projects/{project_id}/filmmaking/storyboard-audit",
    response_model=StoryboardQualityAuditResponse,
)
def api_audit_storyboard_quality(
    project_id: str,
    db: Session = Depends(get_db),
) -> StoryboardQualityAuditResponse:
    try:
        return scene_review_service.audit_storyboard_quality(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/projects/{project_id}/filmmaking/scenes/{scene_id}/review")
def api_review_scene(
    project_id: str,
    scene_id: str,
    payload: SceneReviewUpdateRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return scene_review_service.review_and_update_scene(db, project_id, scene_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/filmmaking/scenes/{scene_id}/preview",
    response_model=ScenePreviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_render_single_scene_preview(
    project_id: str,
    scene_id: str,
    fps: int = Query(default=15, ge=15, le=24),
    db: Session = Depends(get_db),
) -> ScenePreviewResponse:
    try:
        return scene_review_service.render_single_scene_preview(db, project_id, scene_id, fps=fps)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/filmmaking/contact-sheet",
    response_model=ContactSheetResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_contact_sheet(
    project_id: str,
    db: Session = Depends(get_db),
) -> ContactSheetResponse:
    try:
        return scene_review_service.generate_project_contact_sheet(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== 7. M10.3 Flat Vector Music Video Engine ====================


@router.get("/filmmaking/flat-vector/catalog")
def api_get_flat_vector_catalog(db: Session = Depends(get_db)) -> dict:
    return flat_vector_mv_service.get_flat_vector_catalog(db)


@router.post(
    "/projects/{project_id}/flat-vector/generate-composition",
    response_model=RemotionCompositionRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_flat_vector_composition(
    project_id: str,
    payload: FlatVectorGenerateRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return flat_vector_mv_service.generate_flat_vector_composition(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flat-vector/save-style-preset",
    status_code=status.HTTP_201_CREATED,
)
def api_save_flat_vector_style_preset(
    project_id: str,
    payload: FlatVectorStylePresetSaveRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return flat_vector_mv_service.save_flat_vector_style_preset(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flat-vector/render-dual-aspect",
    response_model=FlatVectorDualAspectRenderResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_render_flat_vector_dual_aspect(
    project_id: str,
    payload: FlatVectorDualAspectRenderRequest,
    db: Session = Depends(get_db),
) -> FlatVectorDualAspectRenderResponse:
    try:
        return flat_vector_mv_service.render_flat_vector_dual_aspect(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc
