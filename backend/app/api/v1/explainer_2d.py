from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.explainer_2d import (
    Explainer2DGenerateRequest,
    Explainer2DRenderRequest,
    Explainer2DRenderResponse,
    Explainer2DScenePatchRequest,
)
from app.schemas.remotion import RemotionCompositionRecordResponse
from app.services import explainer_2d_service

router = APIRouter(prefix="/explainer-2d", tags=["explainer-2d-m11-1"])


def _err(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/catalog")
def api_get_explainer_2d_catalog() -> dict:
    return explainer_2d_service.get_explainer_2d_catalog()


@router.post(
    "/projects/{project_id}/generate",
    response_model=RemotionCompositionRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_explainer_2d(
    project_id: str,
    payload: Explainer2DGenerateRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return explainer_2d_service.generate_explainer_2d_composition(db, project_id, payload)
    except Exception as exc:
        raise _err(exc) from exc


@router.put(
    "/projects/{project_id}/scenes/{scene_id}",
    response_model=RemotionCompositionRecordResponse,
)
def api_patch_explainer_2d_scene(
    project_id: str,
    scene_id: str,
    payload: Explainer2DScenePatchRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return explainer_2d_service.patch_explainer_2d_scene(db, project_id, scene_id, payload)
    except Exception as exc:
        raise _err(exc) from exc


@router.post(
    "/projects/{project_id}/render",
    response_model=Explainer2DRenderResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_render_explainer_2d(
    project_id: str,
    payload: Explainer2DRenderRequest,
    db: Session = Depends(get_db),
) -> Explainer2DRenderResponse:
    try:
        return explainer_2d_service.render_explainer_2d_video(db, project_id, payload)
    except Exception as exc:
        raise _err(exc) from exc
