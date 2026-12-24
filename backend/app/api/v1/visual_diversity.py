from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.remotion import RemotionCompositionRecordResponse
from app.schemas.visual_diversity import (
    CharacterBibleUpsertRequest,
    CreativeDirectorBriefRequest,
    EnvironmentBibleUpsertRequest,
    KeyframeCandidateCompareResponse,
    KeyframeCandidateDecisionRequest,
    KeyframeCandidateItem,
    KeyframeCandidatesGenerateRequest,
    LookDevSpec,
    MultiStyleRenderRequest,
    MultiStyleShowcaseBuildRequest,
    ShotDiversityReportResponse,
    VisualCreativeBriefResponse,
    VisualQAReportResponse,
)
from app.services import visual_diversity_service

router = APIRouter(prefix="/visual-engine", tags=["visual-diversity-m10-4"])


def _handle_err(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/catalog")
def api_get_visual_diversity_catalog(db: Session = Depends(get_db)) -> dict:
    return visual_diversity_service.get_visual_diversity_catalog(db)


@router.post(
    "/projects/{project_id}/creative-brief",
    response_model=VisualCreativeBriefResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_creative_brief(
    project_id: str,
    payload: CreativeDirectorBriefRequest,
    db: Session = Depends(get_db),
) -> VisualCreativeBriefResponse:
    try:
        return visual_diversity_service.generate_visual_creative_brief(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.get(
    "/projects/{project_id}/creative-briefs",
    response_model=list[VisualCreativeBriefResponse],
)
def api_list_creative_briefs(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[VisualCreativeBriefResponse]:
    return visual_diversity_service.list_project_visual_briefs(db, project_id)


@router.post(
    "/projects/{project_id}/creative-briefs/{brief_id}/approve",
    response_model=VisualCreativeBriefResponse,
)
def api_approve_creative_brief(
    project_id: str,
    brief_id: str,
    look_dev: LookDevSpec | None = None,
    db: Session = Depends(get_db),
) -> VisualCreativeBriefResponse:
    try:
        return visual_diversity_service.approve_visual_creative_brief(db, project_id, brief_id, look_dev)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/character-bible",
    status_code=status.HTTP_201_CREATED,
)
def api_upsert_character_bible(
    project_id: str,
    payload: CharacterBibleUpsertRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return visual_diversity_service.upsert_character_bible(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/environment-bible",
    status_code=status.HTTP_201_CREATED,
)
def api_upsert_environment_bible(
    project_id: str,
    payload: EnvironmentBibleUpsertRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return visual_diversity_service.upsert_environment_bible(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/keyframes/generate",
    response_model=KeyframeCandidateCompareResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_keyframe_candidates(
    project_id: str,
    payload: KeyframeCandidatesGenerateRequest,
    db: Session = Depends(get_db),
) -> KeyframeCandidateCompareResponse:
    try:
        return visual_diversity_service.generate_keyframe_candidates(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/keyframes/import-manual",
    response_model=KeyframeCandidateItem,
    status_code=status.HTTP_201_CREATED,
)
def api_import_manual_keyframe(
    project_id: str,
    file: UploadFile = File(...),
    scene_id: str | None = Form(default=None),
    style_key: str = Form(default="CINEMATIC_2_5D_ILLUSTRATION"),
    asset_category: str = Form(default="ILLUSTRATION"),
    prompt: str = Form(default=""),
    usage_rights_note: str = Form(default="Nhập thủ công từ Google AI Studio / Google Flow"),
    db: Session = Depends(get_db),
) -> KeyframeCandidateItem:
    try:
        return visual_diversity_service.import_manual_keyframe_candidate(
            db, project_id, file, scene_id, style_key, asset_category, prompt, usage_rights_note
        )
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.get(
    "/projects/{project_id}/keyframes/compare",
    response_model=KeyframeCandidateCompareResponse,
)
def api_compare_keyframe_candidates(
    project_id: str,
    scene_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> KeyframeCandidateCompareResponse:
    return visual_diversity_service.compare_keyframe_candidates(db, project_id, scene_id)


@router.post(
    "/projects/{project_id}/keyframes/{candidate_id}/decide",
    response_model=KeyframeCandidateItem,
)
def api_decide_keyframe_candidate(
    project_id: str,
    candidate_id: str,
    payload: KeyframeCandidateDecisionRequest,
    db: Session = Depends(get_db),
) -> KeyframeCandidateItem:
    try:
        return visual_diversity_service.decide_keyframe_candidate(db, project_id, candidate_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.get(
    "/projects/{project_id}/shot-diversity-report",
    response_model=ShotDiversityReportResponse,
)
def api_get_shot_diversity_report(
    project_id: str,
    db: Session = Depends(get_db),
) -> ShotDiversityReportResponse:
    return visual_diversity_service.compute_shot_diversity_report(db, project_id)


@router.post(
    "/projects/{project_id}/visual-qa",
    response_model=VisualQAReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_run_visual_qa(
    project_id: str,
    db: Session = Depends(get_db),
) -> VisualQAReportResponse:
    try:
        return visual_diversity_service.run_visual_qa_and_contact_sheet(db, project_id)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/showcase/build",
    response_model=RemotionCompositionRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_build_multistyle_showcase(
    project_id: str,
    payload: MultiStyleShowcaseBuildRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return visual_diversity_service.build_multistyle_showcase_composition(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc


@router.post(
    "/projects/{project_id}/showcase/render",
    status_code=status.HTTP_201_CREATED,
)
def api_render_multistyle_video(
    project_id: str,
    payload: MultiStyleRenderRequest,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return visual_diversity_service.render_multistyle_video(db, project_id, payload)
    except Exception as exc:
        raise _handle_err(exc) from exc
