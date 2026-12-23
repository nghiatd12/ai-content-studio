from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_text_provider_dep
from app.db.session import get_db
from app.providers.base import TextGenerationProvider
from app.schemas.knowledge import (
    AttachStyleSourceRequest,
    AttachTechniqueRequest,
    CompareKnowledgeRequest,
    CreativeTechniqueResponse,
    KNOWLEDGE_CATEGORIES,
    KnowledgeSearchResponse,
    SaveInsightsToKnowledgeRequest,
    StyleCollectionCreate,
    StyleCollectionDetailResponse,
    StyleCollectionListItem,
    StyleCollectionUpdate,
    TechniqueCreate,
    TechniqueMergeRequest,
    TechniqueSplitRequest,
    TechniqueUpdate,
)
from app.schemas.knowledge_apply import (
    ApplyKnowledgeToProjectRequest,
    ApplyKnowledgeToProjectResponse,
    ContentStyleApplicationResponse,
    RetrievePreviewRequest,
    RetrievePreviewResponse,
)
from app.services import kb_service, knowledge_apply_service

router = APIRouter(prefix="/knowledge", tags=["Creative Knowledge Base"])


@router.get("/categories")
def api_knowledge_categories() -> list[dict[str, str]]:
    return [{"slug": k, "label": v} for k, v in KNOWLEDGE_CATEGORIES.items()]


@router.get("/search", response_model=KnowledgeSearchResponse)
def api_search_knowledge(
    q: str = Query(default=""),
    category: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    min_rating: int = Query(default=0, ge=0, le=5),
    db: Session = Depends(get_db),
) -> KnowledgeSearchResponse:
    return kb_service.search_knowledge_fts5(
        db,
        q=q,
        category=category,
        tag=tag,
        include_archived=include_archived,
        min_rating=min_rating,
    )


@router.post("/from-insights")
def api_save_insights_to_knowledge(
    payload: SaveInsightsToKnowledgeRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    try:
        return kb_service.save_insights_to_knowledge(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/compare")
def api_compare_knowledge(
    payload: CompareKnowledgeRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return kb_service.compare_knowledge(db, payload)


@router.post("/retrieve-preview", response_model=RetrievePreviewResponse)
def api_retrieve_knowledge_preview(
    payload: RetrievePreviewRequest,
    db: Session = Depends(get_db),
) -> RetrievePreviewResponse:
    return knowledge_apply_service.retrieve_knowledge_context(db, payload)


@router.post("/apply-to-project", response_model=ApplyKnowledgeToProjectResponse)
def api_apply_knowledge_to_project(
    payload: ApplyKnowledgeToProjectRequest,
    db: Session = Depends(get_db),
    provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> ApplyKnowledgeToProjectResponse:
    try:
        return knowledge_apply_service.apply_knowledge_to_project(db, payload, provider)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/applications",
    response_model=list[ContentStyleApplicationResponse],
)
def api_list_project_applications(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[ContentStyleApplicationResponse]:
    return knowledge_apply_service.list_project_style_applications(db, project_id)


# ---------- Style Collections ----------


@router.get("/styles", response_model=list[StyleCollectionListItem])
def api_list_styles(
    category: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    sort_by: str = Query(default="newest"),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[StyleCollectionListItem]:
    return kb_service.list_styles(
        db,
        category=category,
        include_archived=include_archived,
        sort_by=sort_by,
        q=q,
    )


@router.post("/styles", response_model=StyleCollectionDetailResponse, status_code=status.HTTP_201_CREATED)
def api_create_style(
    payload: StyleCollectionCreate,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    return kb_service.create_style(db, payload)


@router.get("/styles/{style_id}", response_model=StyleCollectionDetailResponse)
def api_get_style(
    style_id: str,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách yêu cầu.")
    return kb_service.serialize_style_detail(style)


@router.patch("/styles/{style_id}", response_model=StyleCollectionDetailResponse)
def api_update_style(
    style_id: str,
    payload: StyleCollectionUpdate,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách yêu cầu.")
    return kb_service.update_style(db, style, payload)


@router.delete("/styles/{style_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_style(
    style_id: str,
    db: Session = Depends(get_db),
) -> None:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách yêu cầu.")
    kb_service.delete_style(db, style)


@router.post("/styles/{style_id}/techniques", response_model=StyleCollectionDetailResponse)
def api_attach_technique_to_style(
    style_id: str,
    payload: AttachTechniqueRequest,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách.")
    try:
        return kb_service.attach_technique_to_style(db, style, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/styles/{style_id}/techniques/{technique_id}", response_model=StyleCollectionDetailResponse)
def api_detach_technique_from_style(
    style_id: str,
    technique_id: str,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách.")
    return kb_service.detach_technique_from_style(db, style, technique_id)


@router.post("/styles/{style_id}/sources", response_model=StyleCollectionDetailResponse)
def api_attach_source_to_style(
    style_id: str,
    payload: AttachStyleSourceRequest,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách.")
    try:
        return kb_service.attach_source_to_style(db, style, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/styles/{style_id}/sources/{reference_video_id}", response_model=StyleCollectionDetailResponse)
def api_detach_source_from_style(
    style_id: str,
    reference_video_id: str,
    db: Session = Depends(get_db),
) -> StyleCollectionDetailResponse:
    style = kb_service.get_style(db, style_id)
    if not style:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ sưu tập phong cách.")
    return kb_service.detach_source_from_style(db, style, reference_video_id)


# ---------- Creative Techniques ----------


@router.get("/techniques", response_model=list[CreativeTechniqueResponse])
def api_list_techniques(
    category: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    min_rating: int = Query(default=0, ge=0, le=5),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[CreativeTechniqueResponse]:
    return kb_service.list_techniques(
        db,
        category=category,
        tag=tag,
        include_archived=include_archived,
        min_rating=min_rating,
        q=q,
    )


@router.post("/techniques", response_model=CreativeTechniqueResponse, status_code=status.HTTP_201_CREATED)
def api_create_technique(
    payload: TechniqueCreate,
    db: Session = Depends(get_db),
) -> CreativeTechniqueResponse:
    return kb_service.create_technique(db, payload)


@router.post("/techniques/merge", response_model=CreativeTechniqueResponse)
def api_merge_techniques(
    payload: TechniqueMergeRequest,
    db: Session = Depends(get_db),
) -> CreativeTechniqueResponse:
    try:
        return kb_service.merge_techniques(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/techniques/{technique_id}", response_model=CreativeTechniqueResponse)
def api_get_technique(
    technique_id: str,
    db: Session = Depends(get_db),
) -> CreativeTechniqueResponse:
    tech = kb_service.get_technique(db, technique_id)
    if not tech:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỹ thuật sáng tạo yêu cầu.")
    return kb_service.serialize_technique(tech)


@router.patch("/techniques/{technique_id}", response_model=CreativeTechniqueResponse)
def api_update_technique(
    technique_id: str,
    payload: TechniqueUpdate,
    db: Session = Depends(get_db),
) -> CreativeTechniqueResponse:
    tech = kb_service.get_technique(db, technique_id)
    if not tech:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỹ thuật sáng tạo yêu cầu.")
    return kb_service.update_technique(db, tech, payload)


@router.delete("/techniques/{technique_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_technique(
    technique_id: str,
    db: Session = Depends(get_db),
) -> None:
    tech = kb_service.get_technique(db, technique_id)
    if not tech:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỹ thuật sáng tạo yêu cầu.")
    kb_service.delete_technique(db, tech)


@router.post("/techniques/{technique_id}/split", response_model=list[CreativeTechniqueResponse])
def api_split_technique(
    technique_id: str,
    payload: TechniqueSplitRequest,
    db: Session = Depends(get_db),
) -> list[CreativeTechniqueResponse]:
    tech = kb_service.get_technique(db, technique_id)
    if not tech:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỹ thuật sáng tạo yêu cầu.")
    return kb_service.split_technique(db, tech, payload)
