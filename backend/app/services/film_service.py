from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, selectinload

from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    ContinuityIssue,
    FilmStoryBible,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectBible,
    ProjectStatus,
    ProjectType,
    ProviderCapability,
    RenderOutput,
    Scene,
    Storyboard,
    UsageLedger,
)
from app.providers.base import ProviderError, TextGenerationProvider
from app.schemas.production import (
    ContinuityIssueResponse,
    FilmGenerateRequest,
    FilmProjectCreateRequest,
    FilmStoryBibleResponse,
    FilmStoryBibleUpdateRequest,
    FilmWorkspaceResponse,
    StructuredFilmScreenplayOutput,
)
from app.services.storyboard_service import _create_storyboard_version, _get_or_create_storyboard, _renumber_scenes


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


def _scene_code(order: int) -> str:
    return f"SC-{order:02d}"


def _require_project(db: Session, project_id: str) -> Project:
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.is_deleted.is_(False))
        .first()
    )
    if not proj:
        raise LookupError("Không tìm thấy dự án phim yêu cầu.")
    return proj


def _get_or_create_story_bible(db: Session, project: Project) -> FilmStoryBible:
    sb = db.query(FilmStoryBible).filter(FilmStoryBible.project_id == project.id).first()
    if sb is None:
        sb = FilmStoryBible(
            project_id=project.id,
            genre="SCI_FI",
            logline=project.description or "",
            aspect_ratio_style=project.aspect_ratio or "16:9",
            acts_json=[
                {"act_no": 1, "title": "Hồi I — Thiết lập thế giới & biến cố", "summary": ""},
                {"act_no": 2, "title": "Hồi II — Xung đột & thử thách", "summary": ""},
                {"act_no": 3, "title": "Hồi III — Cao trào & kết thúc", "summary": ""},
            ],
        )
        db.add(sb)
        db.commit()
        db.refresh(sb)
    return sb


def create_film_project(db: Session, payload: FilmProjectCreateRequest) -> FilmWorkspaceResponse:
    project = Project(
        title=payload.title.strip(),
        project_type=ProjectType.AI_FILM.value,
        status=ProjectStatus.DRAFT.value,
        description=payload.logline.strip() or None,
        platform="YOUTUBE",
        aspect_ratio=payload.aspect_ratio,
        target_duration_sec=payload.target_duration_sec,
        language="vi",
    )
    db.add(project)
    db.flush()

    story_bible = FilmStoryBible(
        project_id=project.id,
        genre=payload.genre,
        logline=payload.logline.strip(),
        premise=payload.premise.strip(),
        world_setting=payload.world_setting.strip(),
        aspect_ratio_style=payload.aspect_ratio,
        director_notes=payload.director_notes.strip(),
        acts_json=[
            {"act_no": 1, "title": "Hồi I — Thiết lập thế giới & biến cố", "summary": ""},
            {"act_no": 2, "title": "Hồi II — Phát triển xung đột", "summary": ""},
            {"act_no": 3, "title": "Hồi III — Cao trào & giải quyết", "summary": ""},
        ],
    )
    db.add(story_bible)
    db.add(Storyboard(project_id=project.id, current_version_no=1, approval_status="DRAFT"))
    db.commit()
    return get_film_workspace(db, project.id)


def get_film_workspace(db: Session, project_id: str) -> FilmWorkspaceResponse:
    project = _require_project(db, project_id)
    story_bible = _get_or_create_story_bible(db, project)
    storyboard = _get_or_create_storyboard(db, project.id)
    scenes = sorted(storyboard.scenes, key=lambda s: s.scene_order)
    scene_map = {s.id: s for s in scenes}

    bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id)
        .order_by(ProjectBible.created_at.asc())
        .all()
    )

    def _ser_bible(b: ProjectBible) -> dict[str, Any]:
        return {
            "id": b.id,
            "bible_type": b.bible_type,
            "name": b.name,
            "description": b.description,
            "attributes_json": b.attributes_json or {},
            "reference_asset_id": b.reference_asset_id,
            "reference_image_url": _asset_url(b.reference_asset_id),
            "locked": b.locked,
        }

    issues = (
        db.query(ContinuityIssue)
        .filter(ContinuityIssue.project_id == project.id)
        .order_by(ContinuityIssue.resolved.asc(), ContinuityIssue.created_at.desc())
        .all()
    )
    renders_count = db.query(RenderOutput).filter(RenderOutput.project_id == project.id).count()

    cursor = 0
    ser_scenes: list[dict[str, Any]] = []
    for sc in scenes:
        start = cursor
        end = cursor + max(1, sc.duration_sec)
        cursor = end
        ser_scenes.append(
            {
                "id": sc.id,
                "scene_order": sc.scene_order,
                "scene_code": _scene_code(sc.scene_order),
                "start_sec": start,
                "end_sec": end,
                "title": sc.title,
                "duration_sec": sc.duration_sec,
                "narration_text": sc.narration_text,
                "visual_description": sc.visual_description,
                "shot_type": sc.shot_type,
                "camera_angle": sc.camera_angle,
                "camera_movement": sc.camera_movement,
                "lighting": sc.lighting,
                "mood": sc.mood,
                "image_prompt": sc.image_prompt,
                "video_prompt": sc.video_prompt,
                "approval_status": sc.approval_status,
                "selected_image_url": _asset_url(sc.selected_image_asset_id),
            }
        )

    return FilmWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        aspect_ratio=project.aspect_ratio,
        target_duration_sec=project.target_duration_sec,
        story_bible=FilmStoryBibleResponse(
            id=story_bible.id,
            project_id=story_bible.project_id,
            genre=story_bible.genre,
            logline=story_bible.logline,
            premise=story_bible.premise,
            theme=story_bible.theme,
            world_setting=story_bible.world_setting,
            plot_summary=story_bible.plot_summary,
            acts_json=story_bible.acts_json or [],
            ending_notes=story_bible.ending_notes,
            aspect_ratio_style=story_bible.aspect_ratio_style,
            director_notes=story_bible.director_notes,
            approval_status=story_bible.approval_status,
            updated_at=story_bible.updated_at,
        ),
        characters=[_ser_bible(b) for b in bibles if b.bible_type == "CHARACTER"],
        locations=[_ser_bible(b) for b in bibles if b.bible_type == "LOCATION"],
        visual_bibles=[_ser_bible(b) for b in bibles if b.bible_type == "VISUAL"],
        scenes=ser_scenes,
        continuity_issues=[
            ContinuityIssueResponse(
                id=i.id,
                project_id=i.project_id,
                scene_id=i.scene_id,
                scene_code=_scene_code(scene_map[i.scene_id].scene_order) if i.scene_id in scene_map else None,
                category=i.category,
                severity=i.severity,
                title=i.title,
                description=i.description,
                suggested_fix=i.suggested_fix,
                resolved=i.resolved,
                created_at=i.created_at,
            )
            for i in issues
        ],
        renders_count=renders_count,
    )


def update_story_bible(
    db: Session,
    project_id: str,
    payload: FilmStoryBibleUpdateRequest,
) -> FilmWorkspaceResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_story_bible(db, project)
    for field in (
        "genre",
        "logline",
        "premise",
        "theme",
        "world_setting",
        "plot_summary",
        "ending_notes",
        "aspect_ratio_style",
        "director_notes",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(sb, field, val.strip() if isinstance(val, str) else val)
    if payload.acts_json is not None:
        sb.acts_json = [a.model_dump() for a in payload.acts_json]
    sb.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    return get_film_workspace(db, project.id)


def approve_story_bible(db: Session, project_id: str, user_note: str | None = None) -> FilmWorkspaceResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_story_bible(db, project)
    sb.approval_status = "APPROVED"
    sb.updated_at = _utcnow()
    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.SCRIPT.value,
            target_id=sb.id,
            state=ApprovalState.APPROVED.value,
            user_note=user_note or "Người dùng duyệt Story Bible & kịch bản phim AI.",
        )
    )
    if project.status in (ProjectStatus.DRAFT.value, ProjectStatus.SCRIPT_REVIEW.value):
        project.status = ProjectStatus.SCRIPT_APPROVED.value
    project.updated_at = _utcnow()
    db.commit()
    return get_film_workspace(db, project.id)


def generate_film_screenplay(
    db: Session,
    project_id: str,
    payload: FilmGenerateRequest,
    text_provider: TextGenerationProvider,
) -> FilmWorkspaceResponse:
    project = _require_project(db, project_id)
    story_bible = _get_or_create_story_bible(db, project)
    storyboard = _get_or_create_storyboard(db, project.id)

    approved_scenes = [s for s in storyboard.scenes if s.approval_status == "APPROVED"]

    system_instruction = (
        "Bạn là Biên kịch & Đạo diễn phim ngắn điện ảnh AI.\n"
        "Hãy xây dựng Story Bible (logline, premise, theme, world_setting, 3 hồi, kết thúc), "
        "hồ sơ nhân vật (Character Bible), hồ sơ bối cảnh (Location Bible) và kịch bản đa phân cảnh có tính nhất quán cao.\n"
        "Viết toàn bộ phần mô tả, thoại và hành động bằng TIẾNG VIỆT giàu hình ảnh; viết `image_prompt` và `video_prompt` bằng TIẾNG ANH."
    )
    prompt = (
        f"Tên phim: {project.title}\n"
        f"Thể loại: {story_bible.genre} | Tỷ lệ: {project.aspect_ratio} | Thời lượng mục tiêu: {project.target_duration_sec}s\n"
        f"Logline hiện có: {story_bible.logline}\n"
        f"Bối cảnh hiện có: {story_bible.world_setting}\n"
        f"Chỉ đạo đạo diễn: {payload.director_prompt or story_bible.director_notes}\n"
        f"Số phân cảnh mục tiêu: {payload.target_scenes}\n"
        "Trả về JSON đúng schema gồm Story Bible, nhân vật, bối cảnh và danh sách phân cảnh điện ảnh."
    )

    job = GenerationJob(
        project_id=project.id,
        job_type="AI_FILM_SCREENPLAY",
        provider=text_provider.capabilities.provider_key,
        input_json={"target_scenes": payload.target_scenes, "genre": story_bible.genre},
        status=JobStatus.RUNNING.value,
        progress=20,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(JobEvent(job_id=job.id, event_type="STARTED", message="Bắt đầu tạo Story Bible & kịch bản phim AI qua Gemini."))
    db.commit()

    try:
        res = text_provider.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            response_schema=StructuredFilmScreenplayOutput,
            temperature=0.75,
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=exc.message))
        db.commit()
        raise

    data: StructuredFilmScreenplayOutput = res.data
    story_bible.logline = data.logline.strip()
    story_bible.premise = data.premise.strip()
    story_bible.theme = data.theme.strip()
    story_bible.world_setting = data.world_setting.strip()
    story_bible.plot_summary = data.plot_summary.strip()
    story_bible.acts_json = [a.model_dump() for a in data.acts]
    story_bible.ending_notes = data.ending_notes.strip()
    story_bible.updated_at = _utcnow()

    existing_bible_names = {
        (b.bible_type, b.name.lower())
        for b in db.query(ProjectBible).filter(ProjectBible.project_id == project.id).all()
    }
    for ch in data.characters:
        key = ("CHARACTER", ch.name.strip().lower())
        if key not in existing_bible_names:
            db.add(
                ProjectBible(
                    project_id=project.id,
                    bible_type="CHARACTER",
                    name=ch.name.strip(),
                    description=ch.appearance.strip(),
                    attributes_json={
                        "role": ch.role.strip(),
                        "costume": ch.costume.strip(),
                        "personality": ch.personality.strip(),
                        "voice_profile": ch.voice_profile.strip() or "Kore",
                    },
                    locked=True,
                )
            )
            existing_bible_names.add(key)

    for loc in data.locations:
        key = ("LOCATION", loc.name.strip().lower())
        if key not in existing_bible_names:
            db.add(
                ProjectBible(
                    project_id=project.id,
                    bible_type="LOCATION",
                    name=loc.name.strip(),
                    description=loc.description.strip(),
                    attributes_json={"lighting_palette": loc.lighting_palette.strip()},
                    locked=True,
                )
            )
            existing_bible_names.add(key)

    # Replace draft scenes while protecting approved scenes
    for sc in [s for s in storyboard.scenes if s.approval_status != "APPROVED"]:
        db.delete(sc)
    db.flush()

    created_scenes: list[Scene] = []
    order = len(approved_scenes) + 1
    for item in data.scenes:
        sc = Scene(
            storyboard_id=storyboard.id,
            project_id=project.id,
            scene_order=order,
            title=f"{item.location_heading.strip()} — {item.title.strip()}"[:255],
            duration_sec=item.duration_sec,
            narration_text=item.dialogue_text.strip(),
            visual_description=item.action_description.strip(),
            shot_type=item.shot_type.strip(),
            camera_angle=item.camera_angle.strip(),
            camera_movement=item.camera_movement.strip(),
            lighting=item.lighting.strip(),
            mood=item.mood.strip(),
            image_prompt=item.image_prompt.strip(),
            video_prompt=item.video_prompt.strip(),
            approval_status="DRAFT",
        )
        db.add(sc)
        created_scenes.append(sc)
        order += 1

    db.flush()
    all_scenes = [*approved_scenes, *created_scenes]
    _renumber_scenes(all_scenes)
    _create_storyboard_version(
        db,
        storyboard,
        all_scenes,
        change_summary="Tạo kịch bản phim AI đa phân cảnh từ Story Bible",
        generation_metadata={"provider": res.provider, "model": res.model},
    )

    project.status = ProjectStatus.SCRIPT_REVIEW.value
    project.updated_at = _utcnow()

    job.model = res.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = res.usage.to_dict()
    db.add(JobEvent(job_id=job.id, event_type="SUCCEEDED", message=f"Đã tạo {len(created_scenes)} phân cảnh phim AI."))
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=res.provider,
            model=res.model,
            capability=ProviderCapability.TEXT.value,
            input_tokens=res.usage.input_tokens,
            output_tokens=res.usage.output_tokens,
            total_tokens=res.usage.total_tokens,
            price_source="UNCONFIGURED",
        )
    )
    db.commit()
    db.expire_all()
    return get_film_workspace(db, project.id)


def run_continuity_check(db: Session, project_id: str) -> FilmWorkspaceResponse:
    """Deterministic continuity analyzer inspecting character, costume, location, lighting & media consistency."""
    project = _require_project(db, project_id)
    storyboard = _get_or_create_storyboard(db, project.id)
    scenes = sorted(storyboard.scenes, key=lambda s: s.scene_order)
    bibles = db.query(ProjectBible).filter(ProjectBible.project_id == project.id).all()

    # Clear unresolved automated issues before refreshing
    db.query(ContinuityIssue).filter(
        ContinuityIssue.project_id == project.id,
        ContinuityIssue.resolved.is_(False),
    ).delete()

    chars = [b for b in bibles if b.bible_type == "CHARACTER"]
    locs = [b for b in bibles if b.bible_type == "LOCATION"]

    for ch in chars:
        if not ch.reference_asset_id:
            db.add(
                ContinuityIssue(
                    project_id=project.id,
                    scene_id=None,
                    category="CHARACTER",
                    severity="WARNING",
                    title=f"Nhân vật '{ch.name}' chưa có ảnh tham chiếu khuôn mặt/trang phục",
                    description="Khi tạo ảnh hoặc video đa cảnh mà thiếu ảnh tham chiếu nhân vật, diện mạo và trang phục dễ bị biến đổi giữa các cảnh.",
                    suggested_fix="Mở Studio phân cảnh → Hồ sơ Bible hoặc Studio hình ảnh để tải lên/gắn ảnh tham chiếu cho nhân vật này.",
                )
            )
        costume = (ch.attributes_json or {}).get("costume", "")
        if not costume and not ch.description:
            db.add(
                ContinuityIssue(
                    project_id=project.id,
                    scene_id=None,
                    category="COSTUME",
                    severity="INFO",
                    title=f"Thiếu mô tả trang phục cố định cho '{ch.name}'",
                    description="Chưa ghi rõ đặc điểm trang phục của nhân vật trong Character Bible.",
                    suggested_fix="Bổ sung màu sắc & kiểu trang phục cụ thể vào Character Bible.",
                )
            )

    for loc in locs:
        if not loc.reference_asset_id:
            db.add(
                ContinuityIssue(
                    project_id=project.id,
                    scene_id=None,
                    category="LOCATION",
                    severity="INFO",
                    title=f"Bối cảnh '{loc.name}' chưa có ảnh tham chiếu không gian",
                    description="Thêm 1 ảnh tham chiếu bối cảnh giúp ánh sáng và kiến trúc giữa các góc quay đồng bộ hơn.",
                    suggested_fix="Tải ảnh tham chiếu cho Location Bible này trước khi tạo ảnh hàng loạt.",
                )
            )

    prev_time_marker: str | None = None
    for sc in scenes:
        combined = f"{sc.title} {sc.visual_description} {sc.image_prompt}".lower()
        code = _scene_code(sc.scene_order)
        if not sc.image_prompt.strip():
            db.add(
                ContinuityIssue(
                    project_id=project.id,
                    scene_id=sc.id,
                    category="VISUAL_STYLE",
                    severity="WARNING",
                    title=f"{code}: Chưa có Image Prompt",
                    description=f"Phân cảnh '{sc.title}' chưa có prompt tạo ảnh nên không đảm bảo phong cách hình ảnh nhất quán.",
                    suggested_fix="Bổ sung Image Prompt trong Studio phân cảnh.",
                )
            )
        time_marker = "ĐÊM" if ("đêm" in combined or "night" in combined) else ("NGÀY" if ("ngày" in combined or "day" in combined) else None)
        if prev_time_marker and time_marker and time_marker != prev_time_marker and not sc.lighting.strip():
            db.add(
                ContinuityIssue(
                    project_id=project.id,
                    scene_id=sc.id,
                    category="TIME",
                    severity="WARNING",
                    title=f"{code}: Chuyển mốc thời gian ({prev_time_marker} → {time_marker}) nhưng thiếu ghi chú ánh sáng",
                    description="Thay đổi thời điểm trong ngày giữa hai cảnh liền kề cần ghi rõ hướng ánh sáng để tránh giật tông màu.",
                    suggested_fix="Cập nhật trường Ánh sáng (Lighting) cho phân cảnh này.",
                )
            )
        if time_marker:
            prev_time_marker = time_marker

    db.commit()
    return get_film_workspace(db, project.id)


def toggle_continuity_issue(db: Session, project_id: str, issue_id: str, resolved: bool) -> FilmWorkspaceResponse:
    _require_project(db, project_id)
    row = (
        db.query(ContinuityIssue)
        .filter(ContinuityIssue.id == issue_id, ContinuityIssue.project_id == project_id)
        .first()
    )
    if not row:
        raise LookupError("Không tìm thấy cảnh báo nhất quán yêu cầu.")
    row.resolved = resolved
    db.commit()
    return get_film_workspace(db, project_id)
