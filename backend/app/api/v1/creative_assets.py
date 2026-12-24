from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.creative_asset import (
    BindApprovedEnvironmentToSceneRequest,
    CreativeAssetMetadataUpdate,
    CreativeAssetOut,
    CreativeAssetStudioWorkspaceOut,
    FreeBgRemoveRequest,
    GenerateProgrammaticSvgCharacterRequest,
    ImagePromptBuildRequest,
    ImagePromptBuildResponse,
    ImageQAReportOut,
    SvgColorEditRequest,
    SvgExportPngRequest,
)
from app.services import creative_asset_service

router = APIRouter(prefix="/creative-assets", tags=["Free Creative Asset Studio"])


@router.get("/projects/{project_id}/workspace", response_model=CreativeAssetStudioWorkspaceOut)
def get_workspace(
    project_id: str,
    role: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> CreativeAssetStudioWorkspaceOut:
    return creative_asset_service.get_creative_asset_studio_workspace(db, project_id, role_filter=role)


@router.post("/projects/{project_id}/prompt", response_model=ImagePromptBuildResponse)
def build_prompt(
    project_id: str,
    payload: ImagePromptBuildRequest,
    db: Session = Depends(get_db),
) -> ImagePromptBuildResponse:
    return creative_asset_service.build_image_prompt(db, project_id, payload)


@router.post("/projects/{project_id}/import", response_model=CreativeAssetOut)
async def import_asset(
    project_id: str,
    file: UploadFile = File(...),
    title: str = Form(default=""),
    asset_role: str = Form(default="ILLUSTRATION"),
    asset_origin: str = Form(default="IMPORTED_AI_IMAGE"),
    provider: str = Form(default="google_ai_studio_manual"),
    model: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    original_prompt: str = Form(default=""),
    license_note: str | None = Form(default=None),
    commercial_usage_status: str = Form(default="UNVERIFIED"),
    aspect_ratio: str | None = Form(default=None),
    bible_id: str | None = Form(default=None),
    scene_id: str | None = Form(default=None),
    expression_tag: str | None = Form(default=None),
    pose_tag: str | None = Form(default=None),
    lighting_variant: str = Form(default="NEUTRAL"),
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return await creative_asset_service.import_uploaded_creative_asset(
        db,
        project_id=project_id,
        file=file,
        title=title,
        asset_role=asset_role,
        asset_origin=asset_origin,
        provider=provider,
        model=model,
        source_url=source_url,
        original_prompt=original_prompt,
        license_note=license_note,
        commercial_usage_status=commercial_usage_status,
        aspect_ratio=aspect_ratio,
        bible_id=bible_id,
        scene_id=scene_id,
        expression_tag=expression_tag,
        pose_tag=pose_tag,
        lighting_variant=lighting_variant,
    )


@router.post("/projects/{project_id}/svg-character", response_model=CreativeAssetOut)
def generate_svg_character(
    project_id: str,
    payload: GenerateProgrammaticSvgCharacterRequest,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.create_programmatic_svg_character(db, project_id, payload)


@router.patch("/{creative_asset_id}", response_model=CreativeAssetOut)
def patch_metadata(
    creative_asset_id: str,
    payload: CreativeAssetMetadataUpdate,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.update_creative_asset_metadata(db, creative_asset_id, payload)


@router.post("/{creative_asset_id}/svg-edit-colors", response_model=CreativeAssetOut)
def edit_svg_colors(
    creative_asset_id: str,
    payload: SvgColorEditRequest,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.edit_svg_asset_colors(db, creative_asset_id, payload)


@router.post("/{creative_asset_id}/export-transparent-png", response_model=CreativeAssetOut)
def export_transparent_png(
    creative_asset_id: str,
    payload: SvgExportPngRequest,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.export_svg_to_transparent_png(db, creative_asset_id, payload)


@router.post("/{creative_asset_id}/remove-backdrop-free", response_model=CreativeAssetOut)
def remove_backdrop(
    creative_asset_id: str,
    payload: FreeBgRemoveRequest,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.remove_backdrop_free_local(db, creative_asset_id, payload)


@router.post("/{creative_asset_id}/qa", response_model=ImageQAReportOut)
def run_qa(
    creative_asset_id: str,
    db: Session = Depends(get_db),
) -> ImageQAReportOut:
    from fastapi import HTTPException
    from app.models.creative_asset import CreativeAsset

    item = db.get(CreativeAsset, creative_asset_id)
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên.")
    qa = creative_asset_service.run_image_qa(db, item)
    item.qa_report_json = qa.model_dump()
    db.commit()
    return qa


@router.post("/projects/{project_id}/bind-environment", response_model=CreativeAssetOut)
def bind_environment(
    project_id: str,
    payload: BindApprovedEnvironmentToSceneRequest,
    db: Session = Depends(get_db),
) -> CreativeAssetOut:
    return creative_asset_service.bind_approved_environment_to_scene(
        db,
        project_id=project_id,
        creative_asset_id=payload.creative_asset_id,
        scene_id=payload.scene_id,
    )
