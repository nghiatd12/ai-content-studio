from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_text_provider_dep
from app.db.session import get_db
from app.providers.base import TextGenerationProvider
from app.schemas.project import (
    ApprovalResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectListItem,
    ProjectUpdate,
    ResearchSourceCreate,
    ResearchSourceResponse,
)
from app.schemas.script import (
    ApproveScriptRequest,
    CreateVersionRequest,
    GenerateScriptRequest,
    GenerateScriptResponse,
    RewriteSectionRequest,
    RewriteSectionResponse,
    ScriptResponse,
    ScriptUpdateRequest,
)
from app.services import knowledge_service

router = APIRouter(prefix="/projects", tags=["Projects & Knowledge Studio"])


def _require_project(db: Session, project_id: str):
    project = knowledge_service.get_project_or_404(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án yêu cầu.")
    return project


@router.get("", response_model=list[ProjectListItem])
def api_list_projects(
    project_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProjectListItem]:
    return knowledge_service.list_projects(
        db, project_type=project_type, status=status_filter, q=q
    )


@router.post("", response_model=ProjectDetailResponse, status_code=status.HTTP_201_CREATED)
def api_create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    project = knowledge_service.create_project(db, payload)
    return knowledge_service.serialize_project_detail(project)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def api_get_project(
    project_id: str,
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    project = _require_project(db, project_id)
    return knowledge_service.serialize_project_detail(project)


@router.patch("/{project_id}", response_model=ProjectDetailResponse)
def api_update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    project = _require_project(db, project_id)
    updated = knowledge_service.update_project(db, project, payload)
    return knowledge_service.serialize_project_detail(updated)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_project(
    project_id: str,
    db: Session = Depends(get_db),
) -> None:
    project = _require_project(db, project_id)
    knowledge_service.soft_delete_project(db, project)


@router.post(
    "/{project_id}/sources",
    response_model=ResearchSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_add_source(
    project_id: str,
    payload: ResearchSourceCreate,
    db: Session = Depends(get_db),
) -> ResearchSourceResponse:
    project = _require_project(db, project_id)
    src = knowledge_service.add_research_source(db, project, payload)
    return ResearchSourceResponse.model_validate(src)


@router.delete("/{project_id}/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_source(
    project_id: str,
    source_id: str,
    db: Session = Depends(get_db),
) -> None:
    project = _require_project(db, project_id)
    deleted = knowledge_service.delete_research_source(db, project, source_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu nguồn cần xóa.")


@router.post("/{project_id}/generate-script", response_model=GenerateScriptResponse)
def api_generate_script(
    project_id: str,
    payload: GenerateScriptRequest | None = None,
    db: Session = Depends(get_db),
    provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> GenerateScriptResponse:
    project = _require_project(db, project_id)
    return knowledge_service.generate_knowledge_script(
        db=db,
        project=project,
        provider=provider,
        payload=payload or GenerateScriptRequest(),
    )


@router.get("/{project_id}/script", response_model=ScriptResponse)
def api_get_script(
    project_id: str,
    db: Session = Depends(get_db),
) -> ScriptResponse:
    project = _require_project(db, project_id)
    if project.script is None:
        script = knowledge_service._ensure_script(db, project)
        db.commit()
        return knowledge_service.serialize_script(script)
    return knowledge_service.serialize_script(project.script)


@router.patch("/{project_id}/script", response_model=ScriptResponse)
def api_update_script(
    project_id: str,
    payload: ScriptUpdateRequest,
    db: Session = Depends(get_db),
) -> ScriptResponse:
    project = _require_project(db, project_id)
    return knowledge_service.save_script_edits(db, project, payload)


@router.post("/{project_id}/script/versions", response_model=ScriptResponse)
def api_create_script_version(
    project_id: str,
    payload: CreateVersionRequest,
    db: Session = Depends(get_db),
) -> ScriptResponse:
    project = _require_project(db, project_id)
    return knowledge_service.create_script_version_snapshot(db, project, payload)


@router.post("/{project_id}/script/rewrite-section", response_model=RewriteSectionResponse)
def api_rewrite_script_section(
    project_id: str,
    payload: RewriteSectionRequest,
    db: Session = Depends(get_db),
    provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> RewriteSectionResponse:
    project = _require_project(db, project_id)
    return knowledge_service.rewrite_script_section(
        db=db,
        project=project,
        provider=provider,
        payload=payload,
    )


@router.post("/{project_id}/approve-script")
def api_approve_script(
    project_id: str,
    payload: ApproveScriptRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    project = _require_project(db, project_id)
    try:
        script_res, approval = knowledge_service.approve_project_script(
            db, project, payload or ApproveScriptRequest()
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "script": script_res.model_dump(mode="json"),
        "approval": ApprovalResponse.model_validate(approval).model_dump(mode="json"),
        "project_status": "SCRIPT_APPROVED",
    }
