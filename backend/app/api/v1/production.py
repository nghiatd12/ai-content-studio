from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_audio_provider_dep,
    get_text_provider_dep,
    get_video_provider_dep,
)
from app.db.session import get_db
from app.providers.base import (
    AudioGenerationProvider,
    ProviderError,
    TextGenerationProvider,
    VideoGenerationProvider,
)
from app.schemas.flow_bridge import (
    FlowBatchImportResponse,
    FlowBridgeWorkspaceResponse,
    FlowProjectExportResponse,
    FlowScenePackageExportResponse,
    TakeoutArchiveImportResponse,
)
from app.schemas.production import (
    AudioRenderWorkspaceResponse,
    AudioTrackResponse,
    AudioTrackUpdateRequest,
    BackupInfoResponse,
    BackupRestoreRequest,
    BackupRestoreResponse,
    BackupVerifyResponse,
    DiagnosticsResponse,
    FilmGenerateRequest,
    FilmProjectCreateRequest,
    FilmStoryBibleUpdateRequest,
    FilmWorkspaceResponse,
    FlowHandoffExportResponse,
    RenderEstimateResponse,
    RenderExecuteRequest,
    RenderOutputResponse,
    SubtitleTrackResponse,
    SubtitleUpsertRequest,
    TempCleanupResponse,
    TTSGenerateRequest,
    VideoTakeGenerateRequest,
    VideoTakeResponse,
    VideoTakeUpdateRequest,
    VideoWorkspaceResponse,
)
from app.schemas.music import (
    ApproveMusicStepRequest,
    GenerateLyricsRequest,
    GenerateMusicRequest,
    ManualMusicHandoffResponse,
    MusicStudioWorkspaceResponse,
    PasteLyricsRequest,
    SongProjectResponse,
    UpdateAudioModeRequest,
    UpdateLyricsRequest,
    UpdateTimelineRequest,
)
from app.schemas.remotion import (
    RemotionApproveRequest,
    RemotionCompositionRecordResponse,
    RemotionGenerateConfigRequest,
    RemotionRenderRequest,
    RemotionUpdateRequest,
    RemotionWorkspaceResponse,
)
from app.services import (
    backup_service,
    film_service,
    google_flow_bridge,
    music_studio_service,
    remotion_service,
    render_service,
    video_take_service,
)
from app.services.media_service import MediaProcessingError

router = APIRouter(tags=["Production Suite (M6-M9)"])


def _handle_error(exc: Exception) -> HTTPException:
    from app.services.scene_review_service import FinalRenderGateError

    if isinstance(exc, FinalRenderGateError):
        return HTTPException(status_code=400, detail=exc.detail)
    if isinstance(exc, LookupError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ProviderError):
        return HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message, "retryable": exc.retryable},
        )
    if isinstance(exc, (ValueError, MediaProcessingError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=500, detail=str(exc))
    return HTTPException(
        status_code=500,
        detail=f"Lỗi hệ thống trong quá trình xử lý sản xuất ({type(exc).__name__}: {exc}).",
    )


# ==================== M6: Video Takes & Google Flow Handoff ====================


@router.get("/projects/{project_id}/video-takes", response_model=VideoWorkspaceResponse)
def api_get_video_workspace(
    project_id: str,
    db: Session = Depends(get_db),
    video_provider: VideoGenerationProvider = Depends(get_video_provider_dep),
) -> VideoWorkspaceResponse:
    try:
        return video_take_service.get_video_workspace(db, project_id, video_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/video-takes/generate",
    response_model=list[VideoTakeResponse],
    status_code=status.HTTP_201_CREATED,
)
def api_generate_video_takes(
    project_id: str,
    payload: VideoTakeGenerateRequest,
    db: Session = Depends(get_db),
    video_provider: VideoGenerationProvider = Depends(get_video_provider_dep),
) -> list[VideoTakeResponse]:
    try:
        return video_take_service.generate_video_takes(db, project_id, payload, video_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/scenes/{scene_id}/flow-handoff/export",
    response_model=FlowHandoffExportResponse,
)
def api_export_flow_handoff(
    project_id: str,
    scene_id: str,
    db: Session = Depends(get_db),
) -> FlowHandoffExportResponse:
    try:
        return video_take_service.export_flow_handoff_bundle(db, project_id, scene_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/scenes/{scene_id}/flow-handoff/import",
    response_model=VideoTakeResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_import_flow_take(
    project_id: str,
    scene_id: str,
    file: UploadFile = File(...),
    prompt_used: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    source_model: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> VideoTakeResponse:
    try:
        return video_take_service.import_flow_take(
            db,
            project_id,
            scene_id,
            file,
            prompt_used=prompt_used,
            notes=notes,
            source_model=source_model,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/projects/{project_id}/video-takes/{take_id}", response_model=VideoTakeResponse)
def api_update_video_take(
    project_id: str,
    take_id: str,
    payload: VideoTakeUpdateRequest,
    db: Session = Depends(get_db),
) -> VideoTakeResponse:
    try:
        return video_take_service.update_video_take(db, project_id, take_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.delete(
    "/projects/{project_id}/video-takes/{take_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def api_delete_video_take(
    project_id: str,
    take_id: str,
    db: Session = Depends(get_db),
) -> None:
    try:
        video_take_service.delete_video_take(db, project_id, take_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== Google Flow Bridge (Google AI Pro Primary Workflow) ====================


@router.get("/projects/{project_id}/flow-bridge", response_model=FlowBridgeWorkspaceResponse)
def api_get_flow_bridge_workspace(
    project_id: str,
    db: Session = Depends(get_db),
) -> FlowBridgeWorkspaceResponse:
    try:
        return google_flow_bridge.get_flow_bridge_workspace(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flow-bridge/scenes/{scene_id}/package",
    response_model=FlowScenePackageExportResponse,
)
def api_export_flow_scene_package(
    project_id: str,
    scene_id: str,
    db: Session = Depends(get_db),
) -> FlowScenePackageExportResponse:
    try:
        return google_flow_bridge.export_scene_flow_package(db, project_id, scene_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flow-bridge/export-all",
    response_model=FlowProjectExportResponse,
)
def api_export_flow_project_package(
    project_id: str,
    db: Session = Depends(get_db),
) -> FlowProjectExportResponse:
    try:
        return google_flow_bridge.export_project_flow_package(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flow-bridge/import-batch",
    response_model=FlowBatchImportResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_import_flow_videos_batch(
    project_id: str,
    files: list[UploadFile] = File(...),
    scene_id: str | None = Form(default=None),
    prompt_used: str | None = Form(default=None),
    source_model: str | None = Form(default=None),
    billing_source: str = Form(default="SUBSCRIPTION_CREDITS"),
    notes: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> FlowBatchImportResponse:
    try:
        return google_flow_bridge.import_flow_videos_batch(
            db,
            project_id,
            files,
            scene_id=scene_id or None,
            prompt_used=prompt_used,
            source_model=source_model,
            billing_source=billing_source,
            notes=notes,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/flow-bridge/import-archive",
    response_model=TakeoutArchiveImportResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_import_takeout_archive(
    project_id: str,
    file: UploadFile = File(...),
    default_scene_id: str | None = Form(default=None),
    billing_source: str = Form(default="SUBSCRIPTION_CREDITS"),
    db: Session = Depends(get_db),
) -> TakeoutArchiveImportResponse:
    try:
        return google_flow_bridge.import_takeout_archive(
            db,
            project_id,
            file,
            default_scene_id=default_scene_id or None,
            billing_source=billing_source,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== M7: Audio, Subtitles & FFmpeg Rendering ====================


@router.get("/projects/{project_id}/audio-render", response_model=AudioRenderWorkspaceResponse)
def api_get_audio_render_workspace(
    project_id: str,
    db: Session = Depends(get_db),
    audio_provider: AudioGenerationProvider = Depends(get_audio_provider_dep),
) -> AudioRenderWorkspaceResponse:
    try:
        return render_service.get_audio_render_workspace(db, project_id, audio_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/audio/tts",
    response_model=AudioTrackResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_tts(
    project_id: str,
    payload: TTSGenerateRequest,
    db: Session = Depends(get_db),
    audio_provider: AudioGenerationProvider = Depends(get_audio_provider_dep),
) -> AudioTrackResponse:
    try:
        return render_service.generate_tts_track(db, project_id, payload, audio_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/audio/upload",
    response_model=AudioTrackResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_upload_audio_track(
    project_id: str,
    file: UploadFile = File(...),
    track_type: str = Form(default="MUSIC"),
    title: str | None = Form(default=None),
    scene_id: str | None = Form(default=None),
    volume_db: float = Form(default=-12.0),
    rights_note: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> AudioTrackResponse:
    try:
        return render_service.upload_audio_track(
            db,
            project_id,
            file,
            track_type=track_type,
            title=title,
            scene_id=scene_id,
            volume_db=volume_db,
            rights_note=rights_note,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/projects/{project_id}/audio/{track_id}", response_model=AudioTrackResponse)
def api_update_audio_track(
    project_id: str,
    track_id: str,
    payload: AudioTrackUpdateRequest,
    db: Session = Depends(get_db),
) -> AudioTrackResponse:
    try:
        return render_service.update_audio_track(db, project_id, track_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.delete(
    "/projects/{project_id}/audio/{track_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def api_delete_audio_track(
    project_id: str,
    track_id: str,
    db: Session = Depends(get_db),
) -> None:
    try:
        render_service.delete_audio_track(db, project_id, track_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/projects/{project_id}/subtitles", response_model=SubtitleTrackResponse)
def api_upsert_subtitles(
    project_id: str,
    payload: SubtitleUpsertRequest,
    db: Session = Depends(get_db),
) -> SubtitleTrackResponse:
    try:
        return render_service.upsert_subtitle_track(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/projects/{project_id}/render/estimate", response_model=RenderEstimateResponse)
def api_estimate_render(
    project_id: str,
    preset: str = Query(default="16:9_1080P"),
    db: Session = Depends(get_db),
) -> RenderEstimateResponse:
    try:
        return render_service.estimate_render(db, project_id, preset)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/render",
    response_model=RenderOutputResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_execute_render(
    project_id: str,
    payload: RenderExecuteRequest,
    db: Session = Depends(get_db),
) -> RenderOutputResponse:
    try:
        return render_service.execute_render(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/renders", response_model=list[RenderOutputResponse])
def api_list_renders(
    project_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[RenderOutputResponse]:
    return render_service.list_all_render_outputs(db, project_id)


@router.delete("/renders/{render_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_render(
    render_id: str,
    db: Session = Depends(get_db),
) -> None:
    try:
        render_service.delete_render_output(db, render_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== M8: AI Film Studio ====================


@router.post("/films", response_model=FilmWorkspaceResponse, status_code=status.HTTP_201_CREATED)
def api_create_film_project(
    payload: FilmProjectCreateRequest,
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.create_film_project(db, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.get("/films/{project_id}", response_model=FilmWorkspaceResponse)
def api_get_film_workspace(
    project_id: str,
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.get_film_workspace(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/films/{project_id}/story-bible", response_model=FilmWorkspaceResponse)
def api_update_story_bible(
    project_id: str,
    payload: FilmStoryBibleUpdateRequest,
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.update_story_bible(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/films/{project_id}/approve-story", response_model=FilmWorkspaceResponse)
def api_approve_story_bible(
    project_id: str,
    user_note: str | None = None,
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.approve_story_bible(db, project_id, user_note=user_note)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/films/{project_id}/generate-screenplay", response_model=FilmWorkspaceResponse)
def api_generate_film_screenplay(
    project_id: str,
    payload: FilmGenerateRequest,
    db: Session = Depends(get_db),
    text_provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> FilmWorkspaceResponse:
    try:
        return film_service.generate_film_screenplay(db, project_id, payload, text_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/films/{project_id}/continuity-check", response_model=FilmWorkspaceResponse)
def api_run_continuity_check(
    project_id: str,
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.run_continuity_check(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/films/{project_id}/continuity/{issue_id}", response_model=FilmWorkspaceResponse)
def api_toggle_continuity_issue(
    project_id: str,
    issue_id: str,
    resolved: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> FilmWorkspaceResponse:
    try:
        return film_service.toggle_continuity_issue(db, project_id, issue_id, resolved=resolved)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== M9: Backup, Restore, Cleanup & Diagnostics ====================


@router.get("/system/backups", response_model=list[BackupInfoResponse])
def api_list_backups() -> list[BackupInfoResponse]:
    return backup_service.list_backups()


@router.post("/system/backups", response_model=BackupInfoResponse, status_code=status.HTTP_201_CREATED)
def api_create_backup(db: Session = Depends(get_db)) -> BackupInfoResponse:
    try:
        return backup_service.create_backup(db)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/system/backups/{filename}/verify", response_model=BackupVerifyResponse)
def api_verify_backup(filename: str) -> BackupVerifyResponse:
    try:
        return backup_service.verify_backup(filename)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/system/backups/restore", response_model=BackupRestoreResponse)
def api_restore_backup(
    payload: BackupRestoreRequest,
    db: Session = Depends(get_db),
) -> BackupRestoreResponse:
    try:
        return backup_service.restore_backup(db, payload.filename, confirm_restore=payload.confirm_restore)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/system/cleanup-temp", response_model=TempCleanupResponse)
def api_cleanup_temp() -> TempCleanupResponse:
    return backup_service.cleanup_temp_files()


@router.get("/system/diagnostics", response_model=DiagnosticsResponse)
def api_get_diagnostics(db: Session = Depends(get_db)) -> DiagnosticsResponse:
    return backup_service.get_diagnostics(db)


# ==================== M10: Remotion Video Production Engine ====================


@router.get("/projects/{project_id}/remotion", response_model=RemotionWorkspaceResponse)
def api_get_remotion_workspace(
    project_id: str,
    db: Session = Depends(get_db),
) -> RemotionWorkspaceResponse:
    try:
        return remotion_service.get_remotion_workspace(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/remotion/generate-config",
    response_model=RemotionCompositionRecordResponse,
)
def api_generate_remotion_config(
    project_id: str,
    payload: RemotionGenerateConfigRequest,
    db: Session = Depends(get_db),
    text_provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> RemotionCompositionRecordResponse:
    try:
        return remotion_service.generate_motion_config(db, project_id, payload, text_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.put(
    "/projects/{project_id}/remotion",
    response_model=RemotionCompositionRecordResponse,
)
def api_save_remotion_composition(
    project_id: str,
    payload: RemotionUpdateRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return remotion_service.save_motion_composition(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/remotion/approve",
    response_model=RemotionCompositionRecordResponse,
)
def api_approve_remotion_composition(
    project_id: str,
    payload: RemotionApproveRequest,
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return remotion_service.approve_motion_composition(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/remotion/upload-footage",
    response_model=RemotionCompositionRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_upload_remotion_footage(
    project_id: str,
    scene_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> RemotionCompositionRecordResponse:
    try:
        return remotion_service.upload_real_footage_for_scene(db, project_id, scene_id, file)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/remotion/render",
    response_model=RenderOutputResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_render_remotion_video(
    project_id: str,
    payload: RemotionRenderRequest,
    db: Session = Depends(get_db),
) -> RenderOutputResponse:
    try:
        return remotion_service.execute_remotion_render(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


# ==================== Audio System Update: Singing, Lyrics & Music Timeline ====================


@router.get("/projects/{project_id}/music-studio", response_model=MusicStudioWorkspaceResponse)
def api_get_music_studio(
    project_id: str,
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.get_music_studio_workspace(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.patch("/projects/{project_id}/audio-mode", response_model=MusicStudioWorkspaceResponse)
def api_update_audio_mode(
    project_id: str,
    payload: UpdateAudioModeRequest,
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.update_project_audio_mode(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/generate-lyrics",
    response_model=SongProjectResponse,
)
def api_generate_song_lyrics(
    project_id: str,
    payload: GenerateLyricsRequest,
    db: Session = Depends(get_db),
    text_provider: TextGenerationProvider = Depends(get_text_provider_dep),
) -> SongProjectResponse:
    try:
        return music_studio_service.generate_song_lyrics(db, project_id, payload, text_provider)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.put("/projects/{project_id}/music-studio/lyrics", response_model=SongProjectResponse)
def api_update_song_lyrics(
    project_id: str,
    payload: UpdateLyricsRequest,
    db: Session = Depends(get_db),
) -> SongProjectResponse:
    try:
        return music_studio_service.update_song_lyrics(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/approve-lyrics",
    response_model=SongProjectResponse,
)
def api_approve_song_lyrics(
    project_id: str,
    payload: ApproveMusicStepRequest,
    db: Session = Depends(get_db),
) -> SongProjectResponse:
    try:
        return music_studio_service.approve_song_lyrics(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/generate-music",
    response_model=MusicStudioWorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_generate_song_audio(
    project_id: str,
    payload: GenerateMusicRequest,
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.generate_song_audio(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/import-music",
    response_model=MusicStudioWorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
def api_import_song_audio(
    project_id: str,
    file: UploadFile = File(...),
    audio_role: str = Form(default="SONG_FULL"),
    title: str | None = Form(default=None),
    rights_note: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.import_song_audio(
            db,
            project_id,
            file,
            audio_role=audio_role,
            title=title,
            rights_note=rights_note,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/approve-music",
    response_model=MusicStudioWorkspaceResponse,
)
def api_approve_song_music(
    project_id: str,
    payload: ApproveMusicStepRequest,
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.approve_song_music(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/analyze-timeline",
    response_model=MusicStudioWorkspaceResponse,
)
def api_analyze_music_timeline(
    project_id: str,
    track_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.analyze_track_timeline(db, project_id, track_id=track_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.put(
    "/projects/{project_id}/music-studio/timeline",
    response_model=MusicStudioWorkspaceResponse,
)
def api_update_music_timeline(
    project_id: str,
    payload: UpdateTimelineRequest,
    db: Session = Depends(get_db),
) -> MusicStudioWorkspaceResponse:
    try:
        return music_studio_service.update_music_timeline(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post("/projects/{project_id}/music-studio/sync-to-remotion")
def api_sync_music_to_remotion(
    project_id: str,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return music_studio_service.sync_music_to_remotion(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/build-handoff",
    response_model=ManualMusicHandoffResponse,
)
def api_build_manual_music_handoff(
    project_id: str,
    db: Session = Depends(get_db),
) -> ManualMusicHandoffResponse:
    try:
        return music_studio_service.build_manual_handoff(db, project_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@router.post(
    "/projects/{project_id}/music-studio/paste-lyrics",
    response_model=SongProjectResponse,
)
def api_paste_structured_lyrics(
    project_id: str,
    payload: PasteLyricsRequest,
    db: Session = Depends(get_db),
) -> SongProjectResponse:
    try:
        return music_studio_service.paste_structured_lyrics(db, project_id, payload)
    except Exception as exc:
        raise _handle_error(exc) from exc
