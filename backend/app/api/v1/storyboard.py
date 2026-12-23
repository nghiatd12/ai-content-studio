from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_image_provider_dep, get_text_provider_dep
from app.db.session import get_db
from app.providers.base import ImageGenerationProvider, ProviderError, TextGenerationProvider
from app.schemas.storyboard import (
    ProjectBibleCreateRequest,
    ProjectBibleResponse,
    ProjectBibleUpdateRequest,
    SceneCreateRequest,
    SceneMergeRequest,
    SceneReorderRequest,
    SceneSplitRequest,
    SceneUpdateRequest,
    StoryboardApproveRequest,
    StoryboardDetailResponse,
    StoryboardGenerateRequest,
    StoryboardRestoreRequest,
    VisualApproveRequest,
    VisualCandidateResponse,
    VisualCandidateUpdateRequest,
    VisualGenerateRequest,
    VisualGenerationBatchResponse,
    VisualReferenceAssetResponse,
    VisualWorkspaceResponse,
)
from app.services import storyboard_service
from app.services.storyboard_service import SceneLockedError

router = APIRouter(tags=["Storyboard & Visual Studio"])


def _handle_service_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, SceneLockedError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ProviderError):
        return HTTPException(
            status_code=exc.status_code,
            detail={
                "code": exc.code,
                "message": exc.message,
                "retryable": exc.retryable,
            },
        )
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    return HTTPException(status_code=500, detail="Lỗi hệ thống khi xử lý phân cảnh/hình ảnh.")


# --- Storyboard & Scenes ---


@router.get("/projects/{project_id}/storyboard", response_model=StoryboardDetailResponse)
def api_get_storyboard(
    project_id: str,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.get_storyboard_detail(db, project_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/generate", response_model=StoryboardDetailResponse)
def api_generate_storyboard(
    project_id: str,
    payload: StoryboardGenerateRequest,
    db: Session = Depends(get_db),
    text_provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.generate_storyboard_from_script(db, project_id, payload, text_provider)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post(
    "/projects/{project_id}/storyboard/scenes",
    response_model=StoryboardDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_add_scene(
    project_id: str,
    payload: SceneCreateRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.add_scene(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.patch("/projects/{project_id}/storyboard/scenes/{scene_id}", response_model=StoryboardDetailResponse)
def api_update_scene(
    project_id: str,
    scene_id: str,
    payload: SceneUpdateRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.update_scene(db, project_id, scene_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.delete("/projects/{project_id}/storyboard/scenes/{scene_id}", response_model=StoryboardDetailResponse)
def api_delete_scene(
    project_id: str,
    scene_id: str,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.delete_scene(db, project_id, scene_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/reorder", response_model=StoryboardDetailResponse)
def api_reorder_scenes(
    project_id: str,
    payload: SceneReorderRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.reorder_scenes(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/scenes/{scene_id}/split", response_model=StoryboardDetailResponse)
def api_split_scene(
    project_id: str,
    scene_id: str,
    payload: SceneSplitRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.split_scene(db, project_id, scene_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/scenes/merge", response_model=StoryboardDetailResponse)
def api_merge_scenes(
    project_id: str,
    payload: SceneMergeRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.merge_scenes(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/scenes/{scene_id}/approve", response_model=StoryboardDetailResponse)
def api_approve_scene(
    project_id: str,
    scene_id: str,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.approve_scene(db, project_id, scene_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/scenes/{scene_id}/unlock", response_model=StoryboardDetailResponse)
def api_unlock_scene(
    project_id: str,
    scene_id: str,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.unlock_scene(db, project_id, scene_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/approve", response_model=StoryboardDetailResponse)
def api_approve_storyboard(
    project_id: str,
    payload: StoryboardApproveRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.approve_storyboard(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/storyboard/restore", response_model=StoryboardDetailResponse)
def api_restore_storyboard_version(
    project_id: str,
    payload: StoryboardRestoreRequest,
    db: Session = Depends(get_db),
) -> StoryboardDetailResponse:
    try:
        return storyboard_service.restore_storyboard_version(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


# --- Project Bibles (Character / Location / Visual) ---


@router.get("/projects/{project_id}/bibles", response_model=list[ProjectBibleResponse])
def api_list_bibles(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[ProjectBibleResponse]:
    try:
        return storyboard_service.list_bibles(db, project_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post(
    "/projects/{project_id}/bibles",
    response_model=ProjectBibleResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_create_bible(
    project_id: str,
    payload: ProjectBibleCreateRequest,
    db: Session = Depends(get_db),
) -> ProjectBibleResponse:
    try:
        return storyboard_service.create_bible(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.patch("/projects/{project_id}/bibles/{bible_id}", response_model=ProjectBibleResponse)
def api_update_bible(
    project_id: str,
    bible_id: str,
    payload: ProjectBibleUpdateRequest,
    db: Session = Depends(get_db),
) -> ProjectBibleResponse:
    try:
        return storyboard_service.update_bible(db, project_id, bible_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.delete("/projects/{project_id}/bibles/{bible_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_bible(
    project_id: str,
    bible_id: str,
    db: Session = Depends(get_db),
) -> None:
    try:
        storyboard_service.delete_bible(db, project_id, bible_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post(
    "/projects/{project_id}/bibles/{bible_id}/reference-image",
    response_model=ProjectBibleResponse,
)
def api_upload_bible_reference(
    project_id: str,
    bible_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ProjectBibleResponse:
    try:
        return storyboard_service.upload_bible_reference_image(db, project_id, bible_id, file)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


# --- Visual Studio ---


@router.get("/projects/{project_id}/visuals", response_model=VisualWorkspaceResponse)
def api_get_visual_workspace(
    project_id: str,
    db: Session = Depends(get_db),
) -> VisualWorkspaceResponse:
    try:
        return storyboard_service.get_visual_workspace(db, project_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post(
    "/projects/{project_id}/visuals/references",
    response_model=VisualReferenceAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_upload_visual_reference(
    project_id: str,
    file: UploadFile = File(...),
    label: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> VisualReferenceAssetResponse:
    try:
        return storyboard_service.upload_project_reference_image(db, project_id, file, label=label)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post(
    "/projects/{project_id}/visuals/generate",
    response_model=VisualGenerationBatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_visuals(
    project_id: str,
    payload: VisualGenerateRequest,
    db: Session = Depends(get_db),
    image_provider: ImageGenerationProvider = Depends(get_image_provider_dep),
) -> VisualGenerationBatchResponse:
    try:
        return storyboard_service.generate_visual_candidates(db, project_id, payload, image_provider)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.patch(
    "/projects/{project_id}/visuals/candidates/{candidate_id}",
    response_model=VisualCandidateResponse,
)
def api_update_visual_candidate(
    project_id: str,
    candidate_id: str,
    payload: VisualCandidateUpdateRequest,
    db: Session = Depends(get_db),
) -> VisualCandidateResponse:
    try:
        return storyboard_service.update_visual_candidate(db, project_id, candidate_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.delete(
    "/projects/{project_id}/visuals/candidates/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def api_delete_visual_candidate(
    project_id: str,
    candidate_id: str,
    db: Session = Depends(get_db),
) -> None:
    try:
        storyboard_service.delete_visual_candidate(db, project_id, candidate_id)
    except Exception as exc:
        raise _handle_service_error(exc) from exc


@router.post("/projects/{project_id}/visuals/approve", response_model=VisualWorkspaceResponse)
def api_approve_visuals(
    project_id: str,
    payload: VisualApproveRequest,
    db: Session = Depends(get_db),
) -> VisualWorkspaceResponse:
    try:
        return storyboard_service.approve_visuals(db, project_id, payload)
    except Exception as exc:
        raise _handle_service_error(exc) from exc
