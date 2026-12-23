from __future__ import annotations

import logging
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.storage import (
    ensure_reference_storage,
    ensure_storage_root,
    resolve_storage_path,
    sanitize_segment,
)
from app.db.session import SessionLocal
from app.models import (
    Asset,
    CreativeInsight,
    GenerationJob,
    JobEvent,
    JobStatus,
    Keyframe,
    ProviderCapability,
    ReferenceVideo,
    TranscriptSegment,
    UsageLedger,
    VideoAnalysis,
    VideoAnalysisSegment,
    VideoTranscript,
)
from app.providers.base import ProviderError, VideoAnalysisProvider
from app.providers.registry import get_video_analysis_provider
from app.schemas.reference import (
    AnalyzeReferenceRequest,
    ApproveInsightsRequest,
    CreativeInsightResponse,
    DEFAULT_ANALYSIS_MODULES,
    KeyframeResponse,
    ManualTranscriptRequest,
    ReferenceUrlCreateRequest,
    ReferenceVideoDetailResponse,
    ReferenceVideoListItem,
    StructuredVideoAnalysisOutput,
    TranscriptSegmentResponse,
    VideoAnalysisResponse,
    VideoAnalysisSegmentResponse,
    VideoTranscriptResponse,
)
from app.services.media_service import (
    ALLOWED_VIDEO_EXTENSIONS,
    MediaProcessingError,
    compute_file_sha256,
    extract_audio_track,
    extract_scene_keyframes,
    generate_thumbnail,
    parse_transcript_or_srt,
    probe_video,
)
from app.services.system_service import get_worker_status
from app.services.url_ingest_service import fetch_official_oembed_metadata

logger = logging.getLogger("ai_content_studio.reference_service")

SYSTEM_INSTRUCTION_VIDEO_ANALYSIS = """Bạn là Chuyên gia Phân tích Đạo diễn, Dựng phim & Sáng tạo Nội dung của AI Content Studio.
Nhiệm vụ của bạn là xem xét kỹ tệp video (hình ảnh, nhịp cắt, góc máy, ánh sáng, màu sắc, âm thanh, lời thoại, phụ đề và cấu trúc kể chuyện) để tạo báo cáo phân tích kỹ thuật trung thực bằng tiếng Việt.

QUY TẮC BẮT BUỘC:
1. Trả về toàn bộ nội dung báo cáo bằng tiếng Việt tự nhiên, chuyên nghiệp.
2. Gắn mốc thời gian `start_ms`, `end_ms` (tính bằng milliseconds) khớp chặt với độ dài thật của video (không vượt quá tổng thời lượng video).
3. Phân loại trung thực mức độ tin cậy cho từng phân đoạn và insight:
   - `OBSERVED`: Quan sát trực tiếp rõ ràng trong hình ảnh hoặc âm thanh video.
   - `INFERRED`: Suy luận kỹ thuật hợp lý từ biểu hiện thị giác/âm thanh (ví dụ: phỏng đoán tiêu cự ống kính hoặc cách đặt đèn).
   - `UNKNOWN`: Không đủ bằng chứng trong video.
4. TUYỆT ĐỐI KHÔNG BỊA ĐẶT dữ liệu analytics bên ngoài như tỷ lệ giữ chân (retention %), lượt xem, CTR hay tương tác nếu video không hiển thị trực tiếp các con số đó. Ghi rõ giới hạn này trong `uncertainty_notes`.
5. Nếu video không có lời thoại hoặc không có âm thanh, ghi nhận trung thực trong `audio_analysis` và để `transcript_segments` rỗng.
6. Các bài học trong `creative_insights` phải là nguyên tắc/kỹ thuật sáng tạo tổng quát có thể tái sử dụng cho nội dung nguyên bản mới, không sao chép nguyên văn kịch bản gốc.
7. Chỉ trả về đúng JSON tuân thủ schema StructuredVideoAnalysisOutput."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    if not asset_id:
        return None
    return f"/api/v1/assets/{asset_id}"


def _build_video_analysis_prompt(
    ref: ReferenceVideo,
    enabled_modules: dict[str, bool],
    keyframes: list[Keyframe],
    existing_transcript: VideoTranscript | None,
) -> str:
    active_names = [k for k, v in enabled_modules.items() if v]
    duration_ms = ref.duration_ms or 0
    lines = [
        f"Tiêu đề video tham khảo: {ref.title}",
        f"Nền tảng: {ref.platform}",
        f"Thông số kỹ thuật đo được từ FFprobe: thời lượng={duration_ms}ms (~{duration_ms / 1000:.1f}s), "
        f"kích thước={ref.width or '?'}x{ref.height or '?'}, fps={ref.fps or '?'}, "
        f"video_codec={ref.video_codec or '?'}, has_audio={ref.has_audio} ({ref.audio_codec or 'none'}).",
        f"Các mô-đun người dùng bật phân tích: {', '.join(active_names) if active_names else 'Tất cả'}.",
    ]
    if keyframes:
        kf_list = ", ".join(f"{kf.timestamp_ms}ms" for kf in keyframes)
        lines.append(
            f"Các mốc keyframe đã được FFmpeg trích xuất sẵn (ưu tiên căn chỉnh mốc timeline gần các mốc này nếu phù hợp): {kf_list}."
        )
    if existing_transcript and existing_transcript.full_text.strip():
        lines.append(
            f"\nTranscript do người dùng cung cấp sẵn (ngôn ngữ {existing_transcript.language}):\n"
            f"{existing_transcript.full_text[:6000]}"
        )
    if not ref.local_media_asset_id:
        lines.append(
            "\nLƯU Ý QUAN TRỌNG: Không có tệp video đầy đủ cho mục tham khảo này — chỉ có metadata/transcript. "
            "Mọi nhận xét không thể quan sát trực tiếp hình ảnh phải gắn confidence = 'UNKNOWN' hoặc 'INFERRED' và ghi rõ trong uncertainty_notes."
        )
    return "\n".join(lines)


def get_reference_or_none(db: Session, ref_id: str) -> ReferenceVideo | None:
    return (
        db.query(ReferenceVideo)
        .options(
            selectinload(ReferenceVideo.local_media_asset),
            selectinload(ReferenceVideo.thumbnail_asset),
            selectinload(ReferenceVideo.audio_asset),
            selectinload(ReferenceVideo.keyframes).selectinload(Keyframe.asset),
            selectinload(ReferenceVideo.transcript).selectinload(VideoTranscript.segments),
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.segments).selectinload(VideoAnalysisSegment.keyframe),
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.insights).selectinload(CreativeInsight.keyframe),
        )
        .filter(ReferenceVideo.id == ref_id)
        .first()
    )


def _reload_reference(db: Session, ref_id: str) -> ReferenceVideo:
    db.expire_all()
    loaded = get_reference_or_none(db, ref_id)
    assert loaded is not None
    return loaded


def _latest_job_for_reference(db: Session, ref_id: str) -> GenerationJob | None:
    jobs = (
        db.query(GenerationJob)
        .filter(GenerationJob.job_type == "REFERENCE_VIDEO_ANALYSIS")
        .order_by(GenerationJob.created_at.desc())
        .limit(100)
        .all()
    )
    for j in jobs:
        if isinstance(j.input_json, dict) and j.input_json.get("reference_video_id") == ref_id:
            return j
    return None


def serialize_analysis(analysis: VideoAnalysis) -> VideoAnalysisResponse:
    segments = [
        VideoAnalysisSegmentResponse(
            id=s.id,
            segment_index=s.segment_index,
            start_ms=s.start_ms,
            end_ms=s.end_ms,
            title=s.title,
            segment_role=s.segment_role,
            transcript_excerpt=s.transcript_excerpt,
            visual_summary=s.visual_summary,
            camera_angle=s.camera_angle,
            camera_movement=s.camera_movement,
            editing_technique=s.editing_technique,
            audio_notes=s.audio_notes,
            creative_lesson=s.creative_lesson,
            confidence=s.confidence,
            keyframe_id=s.keyframe_id,
            keyframe_url=_asset_url(s.keyframe.asset_id) if s.keyframe else None,
            evidence_json=s.evidence_json or {},
        )
        for s in sorted(analysis.segments, key=lambda x: (x.start_ms, x.segment_index))
    ]
    insights = [
        CreativeInsightResponse(
            id=ins.id,
            analysis_id=ins.analysis_id,
            reference_video_id=ins.reference_video_id,
            category=ins.category,
            title=ins.title,
            finding=ins.finding,
            lesson=ins.lesson,
            insight_type=ins.insight_type,
            confidence_note=ins.confidence_note,
            start_ms=ins.start_ms,
            end_ms=ins.end_ms,
            keyframe_id=ins.keyframe_id,
            keyframe_url=_asset_url(ins.keyframe.asset_id) if ins.keyframe else None,
            prompt_fragment=ins.prompt_fragment,
            selected_for_kb=ins.selected_for_kb,
            approved_at=ins.approved_at,
            created_at=ins.created_at,
        )
        for ins in analysis.insights
    ]
    return VideoAnalysisResponse(
        id=analysis.id,
        reference_video_id=analysis.reference_video_id,
        job_id=analysis.job_id,
        provider=analysis.provider,
        model=analysis.model,
        analysis_version=analysis.analysis_version,
        enabled_modules_json=analysis.enabled_modules_json or dict(DEFAULT_ANALYSIS_MODULES),
        report_json=analysis.report_json or {},
        overall_confidence_label=analysis.overall_confidence_label,
        status=analysis.status,
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
        segments=segments,
        insights=insights,
    )


def serialize_reference_detail(db: Session, ref: ReferenceVideo) -> ReferenceVideoDetailResponse:
    latest_analysis = ref.analyses[0] if ref.analyses else None
    latest_job = _latest_job_for_reference(db, ref.id)

    keyframes = [
        KeyframeResponse(
            id=kf.id,
            reference_video_id=kf.reference_video_id,
            timestamp_ms=kf.timestamp_ms,
            scene_score=kf.scene_score,
            asset_id=kf.asset_id,
            image_url=_asset_url(kf.asset_id) or "",
            created_at=kf.created_at,
        )
        for kf in sorted(ref.keyframes, key=lambda k: k.timestamp_ms)
    ]

    transcript_resp = None
    if ref.transcript:
        transcript_resp = VideoTranscriptResponse(
            id=ref.transcript.id,
            reference_video_id=ref.transcript.reference_video_id,
            language=ref.transcript.language,
            full_text=ref.transcript.full_text,
            provider=ref.transcript.provider,
            status=ref.transcript.status,
            segments=[
                TranscriptSegmentResponse(
                    id=seg.id,
                    segment_index=seg.segment_index,
                    start_ms=seg.start_ms,
                    end_ms=seg.end_ms,
                    text=seg.text,
                    speaker=seg.speaker,
                )
                for seg in sorted(ref.transcript.segments, key=lambda s: (s.start_ms, s.segment_index))
            ],
            updated_at=ref.transcript.updated_at,
        )

    thumb_url = _asset_url(ref.thumbnail_asset_id) or ref.thumbnail_url

    return ReferenceVideoDetailResponse(
        id=ref.id,
        platform=ref.platform,
        source_url=ref.source_url,
        external_id=ref.external_id,
        title=ref.title,
        creator_name=ref.creator_name,
        description=ref.description,
        embed_html=ref.embed_html,
        thumbnail_url=thumb_url,
        media_url=_asset_url(ref.local_media_asset_id),
        audio_url=_asset_url(ref.audio_asset_id),
        has_local_media=bool(ref.local_media_asset_id),
        duration_ms=ref.duration_ms,
        width=ref.width,
        height=ref.height,
        fps=ref.fps,
        video_codec=ref.video_codec,
        audio_codec=ref.audio_codec,
        has_audio=ref.has_audio,
        rights_note=ref.rights_note,
        ingest_status=ref.ingest_status,
        analysis_modules_json=ref.analysis_modules_json or dict(DEFAULT_ANALYSIS_MODULES),
        error_message=ref.error_message,
        keyframes=keyframes,
        transcript=transcript_resp,
        latest_analysis=serialize_analysis(latest_analysis) if latest_analysis else None,
        latest_job=(
            {
                "id": latest_job.id,
                "status": latest_job.status,
                "progress": latest_job.progress,
                "error_code": latest_job.error_code,
                "error_message": latest_job.error_message,
                "model": latest_job.model,
                "created_at": latest_job.created_at.isoformat(),
                "updated_at": latest_job.updated_at.isoformat(),
            }
            if latest_job
            else None
        ),
        created_at=ref.created_at,
        updated_at=ref.updated_at,
    )


def list_reference_videos(db: Session) -> list[ReferenceVideoListItem]:
    refs = (
        db.query(ReferenceVideo)
        .options(
            selectinload(ReferenceVideo.keyframes),
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.insights),
        )
        .order_by(ReferenceVideo.created_at.desc())
        .all()
    )
    items: list[ReferenceVideoListItem] = []
    for ref in refs:
        latest = ref.analyses[0] if ref.analyses else None
        latest_job = _latest_job_for_reference(db, ref.id)
        insights = latest.insights if latest else []
        items.append(
            ReferenceVideoListItem(
                id=ref.id,
                platform=ref.platform,
                source_url=ref.source_url,
                title=ref.title,
                creator_name=ref.creator_name,
                ingest_status=ref.ingest_status,
                duration_ms=ref.duration_ms,
                width=ref.width,
                height=ref.height,
                fps=ref.fps,
                has_local_media=bool(ref.local_media_asset_id),
                thumbnail_url=_asset_url(ref.thumbnail_asset_id) or ref.thumbnail_url,
                keyframes_count=len(ref.keyframes),
                insights_count=len(insights),
                selected_insights_count=sum(1 for i in insights if i.selected_for_kb),
                latest_analysis_id=latest.id if latest else None,
                latest_job_status=latest_job.status if latest_job else None,
                latest_job_progress=latest_job.progress if latest_job else None,
                created_at=ref.created_at,
                updated_at=ref.updated_at,
            )
        )
    return items


def ingest_reference_url(db: Session, payload: ReferenceUrlCreateRequest) -> ReferenceVideoDetailResponse:
    meta = fetch_official_oembed_metadata(payload.url, fallback_title=payload.title)
    ref = ReferenceVideo(
        platform=meta.platform,
        source_url=meta.normalized_url,
        external_id=meta.external_id,
        title=meta.title,
        creator_name=meta.creator_name,
        description=meta.note,
        embed_html=meta.embed_html,
        thumbnail_url=meta.thumbnail_url,
        rights_note=payload.rights_note,
        ingest_status="NEEDS_MEDIA_UPLOAD",
        analysis_modules_json=dict(DEFAULT_ANALYSIS_MODULES),
    )
    db.add(ref)
    db.commit()
    loaded = _reload_reference(db, ref.id)
    return serialize_reference_detail(db, loaded)


def upload_reference_video(
    db: Session,
    upload: UploadFile,
    *,
    title: str | None = None,
    rights_note: str | None = None,
    reference_id: str | None = None,
) -> ReferenceVideoDetailResponse:
    settings = get_settings()
    orig_name = upload.filename or "reference.mp4"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError(
            f"Định dạng tệp '{ext or 'không xác định'}' không được hỗ trợ. Chỉ chấp nhận: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}."
        )

    max_bytes = settings.max_reference_upload_mb * 1024 * 1024

    ref: ReferenceVideo | None = None
    if reference_id:
        ref = get_reference_or_none(db, reference_id)
        if not ref:
            raise ValueError("Không tìm thấy video tham khảo để đính kèm tệp.")
    else:
        default_title = (title or Path(orig_name).stem or "Video tham khảo cục bộ").strip()[:255]
        ref = ReferenceVideo(
            platform="LOCAL",
            title=default_title,
            rights_note=rights_note,
            ingest_status="MEDIA_VALIDATION",
            analysis_modules_json=dict(DEFAULT_ANALYSIS_MODULES),
        )
        db.add(ref)
        db.flush()

    storage_root = ensure_storage_root()
    ref_dir = ensure_reference_storage(ref.id, storage_root)
    safe_filename = sanitize_segment(Path(orig_name).stem)[:80] + ext
    dest_path = ref_dir / "original" / safe_filename

    written = 0
    try:
        with dest_path.open("wb") as out:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise ValueError(
                        f"Tệp video vượt quá giới hạn cấu hình ({settings.max_reference_upload_mb} MB)."
                    )
                out.write(chunk)
        if written == 0:
            raise ValueError("Tệp video tải lên bị rỗng (0 byte).")

        probe = probe_video(dest_path)
    except Exception:
        dest_path.unlink(missing_ok=True)
        db.rollback()
        raise

    rel_video_path = dest_path.relative_to(storage_root).as_posix()
    mime = upload.content_type or (
        "video/mp4" if ext == ".mp4" else "video/quicktime" if ext == ".mov" else "video/webm"
    )
    video_asset = Asset(
        media_type="VIDEO",
        relative_path=rel_video_path,
        original_filename=orig_name[:255],
        mime_type=mime,
        size_bytes=probe.size_bytes,
        sha256=compute_file_sha256(dest_path),
        width=probe.width,
        height=probe.height,
        duration_ms=probe.duration_ms,
        metadata_json={"video_codec": probe.video_codec, "audio_codec": probe.audio_codec, "fps": probe.fps},
    )
    db.add(video_asset)
    db.flush()

    # Generate preview thumbnail via FFmpeg
    thumb_asset_id: str | None = None
    thumb_path = ref_dir / "keyframes" / "thumbnail.jpg"
    try:
        generate_thumbnail(dest_path, thumb_path, probe.duration_ms)
        thumb_rel = thumb_path.relative_to(storage_root).as_posix()
        thumb_asset = Asset(
            media_type="THUMBNAIL",
            relative_path=thumb_rel,
            original_filename="thumbnail.jpg",
            mime_type="image/jpeg",
            size_bytes=thumb_path.stat().st_size,
            sha256=compute_file_sha256(thumb_path),
            metadata_json={"source_video_asset_id": video_asset.id},
        )
        db.add(thumb_asset)
        db.flush()
        thumb_asset_id = thumb_asset.id
    except MediaProcessingError as exc:
        logger.warning("Thumbnail generation failed for %s: %s", ref.id, exc)

    if title and title.strip():
        ref.title = title.strip()[:255]
    if rights_note is not None:
        ref.rights_note = rights_note
    ref.local_media_asset_id = video_asset.id
    if thumb_asset_id:
        ref.thumbnail_asset_id = thumb_asset_id
    ref.duration_ms = probe.duration_ms
    ref.width = probe.width
    ref.height = probe.height
    ref.fps = probe.fps
    ref.video_codec = probe.video_codec
    ref.audio_codec = probe.audio_codec
    ref.has_audio = probe.has_audio
    ref.ingest_status = "IMPORTED"
    ref.error_message = None
    ref.updated_at = _utcnow()
    db.commit()

    loaded = _reload_reference(db, ref.id)
    return serialize_reference_detail(db, loaded)


def save_manual_transcript(
    db: Session, ref: ReferenceVideo, payload: ManualTranscriptRequest
) -> ReferenceVideoDetailResponse:
    parsed = parse_transcript_or_srt(payload.text)
    if ref.transcript is None:
        transcript = VideoTranscript(
            reference_video_id=ref.id,
            language=payload.language,
            full_text=payload.text.strip(),
            provider="user_manual",
            status="USER_PROVIDED",
        )
        db.add(transcript)
        db.flush()
    else:
        transcript = ref.transcript
        transcript.language = payload.language
        transcript.full_text = payload.text.strip()
        transcript.provider = "user_manual"
        transcript.status = "USER_PROVIDED"
        transcript.updated_at = _utcnow()
        db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == transcript.id).delete()

    for idx, seg in enumerate(parsed):
        db.add(
            TranscriptSegment(
                transcript_id=transcript.id,
                segment_index=idx,
                start_ms=int(seg["start_ms"]),
                end_ms=int(seg["end_ms"]),
                text=str(seg["text"]),
            )
        )
    ref.updated_at = _utcnow()
    db.commit()
    return serialize_reference_detail(db, _reload_reference(db, ref.id))


def delete_reference_video(db: Session, ref: ReferenceVideo) -> None:
    ref_id = ref.id
    db.delete(ref)
    db.commit()
    storage_root = ensure_storage_root()
    ref_dir = storage_root / "reference-library" / sanitize_segment(ref_id)
    if ref_dir.exists():
        shutil.rmtree(ref_dir, ignore_errors=True)


def _match_nearest_keyframe(keyframes: list[Keyframe], start_ms: int, end_ms: int) -> Keyframe | None:
    if not keyframes:
        return None
    midpoint = (start_ms + end_ms) // 2 if end_ms >= start_ms else start_ms
    return min(keyframes, key=lambda kf: abs(kf.timestamp_ms - midpoint))


def _check_job_cancelled(db: Session, job_id: str) -> bool:
    row = db.query(GenerationJob.status).filter(GenerationJob.id == job_id).first()
    return bool(row and row[0] == JobStatus.CANCELLED.value)


def _update_job_stage(
    db: Session,
    job: GenerationJob,
    ref: ReferenceVideo,
    *,
    ingest_status: str,
    progress: int,
    event_type: str,
    message: str,
) -> None:
    ref.ingest_status = ingest_status
    ref.updated_at = _utcnow()
    job.progress = progress
    job.updated_at = _utcnow()
    db.add(JobEvent(job_id=job.id, event_type=event_type, message=message))
    db.commit()


def process_reference_analysis_job(
    db: Session,
    job_id: str,
    video_provider: VideoAnalysisProvider | None = None,
) -> None:
    """Execute the full M2 Video Reference Lab pipeline for a queued/running job."""
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        return
    if job.status == JobStatus.CANCELLED.value:
        return

    ref_id = str((job.input_json or {}).get("reference_video_id") or "")
    ref = get_reference_or_none(db, ref_id)
    if not ref:
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = "REFERENCE_NOT_FOUND"
        job.error_message = "Không tìm thấy video tham khảo tương ứng."
        job.completed_at = _utcnow()
        db.commit()
        return

    provider = video_provider or get_video_analysis_provider(db)
    modules = dict(DEFAULT_ANALYSIS_MODULES)
    if isinstance((job.input_json or {}).get("modules"), dict):
        modules.update(job.input_json["modules"])
    model_override = (job.input_json or {}).get("model_override")

    if job.status in (JobStatus.PENDING.value, JobStatus.QUEUED.value):
        job.status = JobStatus.RUNNING.value
        job.started_at = _utcnow()
    job.progress = 10
    ref.error_message = None
    _update_job_stage(
        db,
        job,
        ref,
        ingest_status="MEDIA_VALIDATION",
        progress=12,
        event_type="STAGE_VALIDATION",
        message="Đang kiểm tra tệp media cục bộ và cấu hình mô-đun phân tích...",
    )

    storage_root = ensure_storage_root()
    video_path: Path | None = None
    if ref.local_media_asset:
        video_path = resolve_storage_path(ref.local_media_asset.relative_path, storage_root)
        if not video_path.exists():
            video_path = None

    has_manual_transcript = bool(ref.transcript and ref.transcript.full_text.strip())
    if video_path is None and not has_manual_transcript:
        msg = (
            "Chưa có tệp video cục bộ hoặc transcript để phân tích. "
            "Với URL TikTok/YouTube, hãy tải lên tệp video bạn có quyền sử dụng hoặc nhập transcript trước khi chạy phân tích."
        )
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = "NEEDS_MEDIA_UPLOAD"
        job.error_message = msg
        job.completed_at = _utcnow()
        ref.ingest_status = "NEEDS_MEDIA_UPLOAD"
        ref.error_message = msg
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=msg))
        db.commit()
        return

    try:
        # Stage 2: Extract audio & keyframes (when local video file exists)
        if video_path is not None:
            ref_dir = ensure_reference_storage(ref.id, storage_root)
            if ref.has_audio and not ref.audio_asset_id:
                if _check_job_cancelled(db, job.id):
                    return
                _update_job_stage(
                    db,
                    job,
                    ref,
                    ingest_status="EXTRACTING",
                    progress=25,
                    event_type="STAGE_AUDIO",
                    message="Đang trích xuất luồng âm thanh bằng FFmpeg...",
                )
                audio_out = ref_dir / "audio" / "extracted_audio.mp3"
                extract_audio_track(video_path, audio_out)
                audio_asset = Asset(
                    media_type="AUDIO",
                    relative_path=audio_out.relative_to(storage_root).as_posix(),
                    original_filename="extracted_audio.mp3",
                    mime_type="audio/mpeg",
                    size_bytes=audio_out.stat().st_size,
                    sha256=compute_file_sha256(audio_out),
                    duration_ms=ref.duration_ms,
                    metadata_json={"source_reference_id": ref.id},
                )
                db.add(audio_asset)
                db.flush()
                ref.audio_asset_id = audio_asset.id
                db.commit()

            if _check_job_cancelled(db, job.id):
                return

            _update_job_stage(
                db,
                job,
                ref,
                ingest_status="KEYFRAME_EXTRACTION",
                progress=45,
                event_type="STAGE_KEYFRAMES",
                message="Đang phát hiện chuyển cảnh và trích xuất khung hình đại diện (keyframes)...",
            )
            extracted_kfs = extract_scene_keyframes(
                video_path,
                ref_dir / "keyframes",
                duration_ms=ref.duration_ms or 5000,
                max_keyframes=get_settings().max_keyframes_per_video,
            )
            # Replace previous keyframes for this reference video
            db.query(Keyframe).filter(Keyframe.reference_video_id == ref.id).delete()
            db.flush()
            for kf in extracted_kfs:
                kf_asset = Asset(
                    media_type="KEYFRAME",
                    relative_path=kf.path.relative_to(storage_root).as_posix(),
                    original_filename=kf.path.name,
                    mime_type="image/jpeg",
                    size_bytes=kf.size_bytes,
                    sha256=kf.sha256,
                    width=kf.width,
                    height=kf.height,
                    metadata_json={"timestamp_ms": kf.timestamp_ms, "scene_score": kf.scene_score},
                )
                db.add(kf_asset)
                db.flush()
                db.add(
                    Keyframe(
                        reference_video_id=ref.id,
                        timestamp_ms=kf.timestamp_ms,
                        scene_score=kf.scene_score,
                        asset_id=kf_asset.id,
                        image_hash=kf.sha256,
                    )
                )
            db.commit()

        if _check_job_cancelled(db, job.id):
            return

        ref = _reload_reference(db, ref.id)

        # Stage 3: Multimodal Gemini Analysis
        _update_job_stage(
            db,
            job,
            ref,
            ingest_status="ANALYZING",
            progress=65,
            event_type="STAGE_AI_ANALYZING",
            message="Đang gửi media tới Gemini đa phương thức để phân tích kịch bản, hình ảnh, âm thanh và timeline...",
        )

        prompt = _build_video_analysis_prompt(ref, modules, ref.keyframes, ref.transcript)
        keyframe_paths = [
            str(resolve_storage_path(kf.asset.relative_path, storage_root))
            for kf in ref.keyframes
            if kf.asset
        ]

        result = provider.analyze_video(
            video_path=str(video_path) if video_path else None,
            system_instruction=SYSTEM_INSTRUCTION_VIDEO_ANALYSIS,
            prompt=prompt,
            response_schema=StructuredVideoAnalysisOutput,
            model=model_override,
            keyframe_paths=keyframe_paths,
            is_cancelled=lambda: _check_job_cancelled(db, job.id),
        )

        if _check_job_cancelled(db, job.id):
            return

        parsed = result.data

        # Persist AI-extracted transcript if user didn't provide manual transcript
        if parsed.transcript_segments and not has_manual_transcript:
            full_text = "\n".join(s.text for s in parsed.transcript_segments if s.text.strip())
            if ref.transcript is None:
                tr = VideoTranscript(
                    reference_video_id=ref.id,
                    language=parsed.transcript_language or "vi",
                    full_text=full_text,
                    provider=result.provider,
                    status="SUCCEEDED",
                )
                db.add(tr)
                db.flush()
            else:
                tr = ref.transcript
                tr.language = parsed.transcript_language or "vi"
                tr.full_text = full_text
                tr.provider = result.provider
                tr.status = "SUCCEEDED"
                db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == tr.id).delete()

            for idx, seg in enumerate(parsed.transcript_segments):
                db.add(
                    TranscriptSegment(
                        transcript_id=tr.id,
                        segment_index=idx,
                        start_ms=seg.start_ms,
                        end_ms=max(seg.end_ms, seg.start_ms),
                        text=seg.text,
                        speaker=seg.speaker,
                    )
                )

        next_ver = (max((a.analysis_version for a in ref.analyses), default=0)) + 1
        max_duration = ref.duration_ms or 0

        report_payload = {
            "overview": parsed.overview,
            "hook_analysis": parsed.hook_analysis,
            "story_structure": parsed.story_structure,
            "visual_style_analysis": parsed.visual_style_analysis,
            "camera_analysis": parsed.camera_analysis,
            "editing_rhythm_analysis": parsed.editing_rhythm_analysis,
            "audio_analysis": parsed.audio_analysis,
            "subtitles_analysis": parsed.subtitles_analysis,
            "cta_analysis": parsed.cta_analysis,
            "strengths": parsed.strengths,
            "weaknesses": parsed.weaknesses,
            "uncertainty_notes": parsed.uncertainty_notes,
            "style_dna": parsed.style_dna.model_dump(),
            "timestamp_tolerance_ms": 1500,
            "analysis_mode": "FULL_VIDEO" if video_path is not None else "PARTIAL_TRANSCRIPT_ONLY",
        }

        analysis = VideoAnalysis(
            reference_video_id=ref.id,
            job_id=job.id,
            provider=result.provider,
            model=result.model,
            analysis_version=next_ver,
            enabled_modules_json=modules,
            report_json=report_payload,
            overall_confidence_label=parsed.overall_confidence,
            status="SUCCEEDED" if video_path is not None else "PARTIAL",
        )
        db.add(analysis)
        db.flush()

        for idx, seg in enumerate(parsed.timeline_segments):
            s_ms = min(seg.start_ms, max_duration) if max_duration > 0 else seg.start_ms
            e_ms = min(max(seg.end_ms, s_ms), max_duration) if max_duration > 0 else max(seg.end_ms, s_ms)
            matched_kf = _match_nearest_keyframe(ref.keyframes, s_ms, e_ms)
            db.add(
                VideoAnalysisSegment(
                    analysis_id=analysis.id,
                    segment_index=idx,
                    start_ms=s_ms,
                    end_ms=e_ms,
                    title=seg.title[:255],
                    segment_role=seg.segment_role,
                    transcript_excerpt=seg.transcript_excerpt,
                    visual_summary=seg.visual_summary,
                    camera_angle=seg.camera_angle[:120],
                    camera_movement=seg.camera_movement[:120],
                    editing_technique=seg.editing_technique[:160],
                    audio_notes=seg.audio_notes,
                    creative_lesson=seg.creative_lesson,
                    confidence=seg.confidence,
                    keyframe_id=matched_kf.id if matched_kf else None,
                    evidence_json={
                        "matched_keyframe_timestamp_ms": matched_kf.timestamp_ms if matched_kf else None,
                        "timestamp_delta_ms": abs(matched_kf.timestamp_ms - s_ms) if matched_kf else None,
                    },
                )
            )

        for ins in parsed.creative_insights:
            s_ms = ins.start_ms
            e_ms = ins.end_ms
            matched_kf = (
                _match_nearest_keyframe(ref.keyframes, s_ms, e_ms or s_ms)
                if s_ms is not None
                else None
            )
            db.add(
                CreativeInsight(
                    analysis_id=analysis.id,
                    reference_video_id=ref.id,
                    category=ins.category,
                    title=ins.title[:255],
                    finding=ins.finding,
                    lesson=ins.lesson,
                    insight_type=ins.insight_type,
                    confidence_note=ins.confidence_note,
                    start_ms=s_ms,
                    end_ms=e_ms,
                    keyframe_id=matched_kf.id if matched_kf else None,
                    prompt_fragment=ins.prompt_fragment,
                    selected_for_kb=False,
                )
            )

        db.add(
            UsageLedger(
                job_id=job.id,
                project_id=None,
                provider=result.provider,
                model=result.model,
                capability=ProviderCapability.TRANSCRIPTION.value,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                total_tokens=result.usage.total_tokens,
                usage_units_json=result.usage.raw,
                estimated_cost_usd=None,
                actual_cost_usd=None,
                currency="USD",
                price_source="UNCONFIGURED",
            )
        )

        job.model = result.model
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.actual_usage_json = result.usage.to_dict()
        job.output_json = {
            "analysis_id": analysis.id,
            "segments_count": len(parsed.timeline_segments),
            "insights_count": len(parsed.creative_insights),
            "keyframes_count": len(ref.keyframes),
        }
        job.completed_at = _utcnow()
        ref.ingest_status = "REPORT_REVIEW" if video_path is not None else "PARTIAL_ANALYSIS"
        ref.error_message = None
        ref.updated_at = _utcnow()
        db.add(
            JobEvent(
                job_id=job.id,
                event_type="SUCCEEDED",
                message=(
                    f"Hoàn tất phân tích video: {len(parsed.timeline_segments)} phân đoạn timeline, "
                    f"{len(parsed.creative_insights)} bài học sáng tạo."
                ),
            )
        )
        db.commit()
    except ProviderError as err:
        job.status = JobStatus.CANCELLED.value if err.code == "JOB_CANCELLED" else JobStatus.FAILED.value
        job.progress = 100
        job.error_code = err.code
        job.error_message = err.message
        job.completed_at = _utcnow()
        ref.ingest_status = "IMPORTED" if err.code == "JOB_CANCELLED" else "FAILED"
        ref.error_message = None if err.code == "JOB_CANCELLED" else err.message
        ref.updated_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type=job.status, message=err.message))
        db.commit()
    except (MediaProcessingError, Exception) as exc:
        logger.exception("Reference analysis failed for %s: %s", ref.id, exc)
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = "ANALYSIS_ERROR"
        job.error_message = str(exc)
        job.completed_at = _utcnow()
        ref.ingest_status = "FAILED"
        ref.error_message = str(exc)
        ref.updated_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=str(exc)))
        db.commit()


def _run_job_in_background_thread(job_id: str, video_provider: VideoAnalysisProvider | None) -> None:
    db = SessionLocal()
    try:
        process_reference_analysis_job(db, job_id, video_provider=video_provider)
    finally:
        db.close()


def trigger_reference_analysis(
    db: Session,
    ref: ReferenceVideo,
    payload: AnalyzeReferenceRequest,
    video_provider: VideoAnalysisProvider | None = None,
) -> dict[str, Any]:
    if not ref.local_media_asset_id and not (ref.transcript and ref.transcript.full_text.strip()):
        raise ValueError(
            "Video tham khảo này mới chỉ có URL/metadata. Hãy tải lên tệp video hợp lệ hoặc nhập transcript trước khi phân tích."
        )

    modules = dict(DEFAULT_ANALYSIS_MODULES)
    if payload.modules:
        modules.update(payload.modules)
    ref.analysis_modules_json = modules
    ref.error_message = None
    ref.updated_at = _utcnow()

    job = GenerationJob(
        project_id=None,
        job_type="REFERENCE_VIDEO_ANALYSIS",
        provider="gemini_video_analysis",
        model=payload.model_override,
        input_json={
            "reference_video_id": ref.id,
            "modules": modules,
            "model_override": payload.model_override,
        },
        status=JobStatus.QUEUED.value,
        progress=5,
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="QUEUED",
            message=f"Đã đưa video '{ref.title}' vào hàng đợi phân tích.",
        )
    )
    db.commit()

    if not payload.run_async:
        process_reference_analysis_job(db, job.id, video_provider=video_provider)
        refreshed_job = db.query(GenerationJob).filter(GenerationJob.id == job.id).first()
        reloaded = _reload_reference(db, ref.id)
        return {
            "job_id": job.id,
            "job_status": refreshed_job.status if refreshed_job else job.status,
            "reference": serialize_reference_detail(db, reloaded).model_dump(mode="json"),
        }

    # If standalone worker process is not online, spawn safe background thread so user doesn't hang in QUEUED
    worker = get_worker_status(db)
    if not worker.get("online"):
        t = threading.Thread(
            target=_run_job_in_background_thread,
            args=(job.id, video_provider),
            daemon=True,
        )
        t.start()

    reloaded = _reload_reference(db, ref.id)
    return {
        "job_id": job.id,
        "job_status": job.status,
        "reference": serialize_reference_detail(db, reloaded).model_dump(mode="json"),
    }


def approve_reference_insights(
    db: Session,
    ref: ReferenceVideo,
    payload: ApproveInsightsRequest,
) -> VideoAnalysisResponse:
    if not ref.analyses:
        raise ValueError("Video tham khảo này chưa có báo cáo phân tích nào.")
    latest = ref.analyses[0]
    selected_set = set(payload.insight_ids)
    now = _utcnow()
    any_selected = False
    for ins in latest.insights:
        if ins.id in selected_set:
            ins.selected_for_kb = True
            ins.approved_at = now
            any_selected = True
        elif payload.deselect_others:
            ins.selected_for_kb = False
            ins.approved_at = None

    if any_selected:
        ref.ingest_status = "COMPLETED"
    ref.updated_at = now
    db.commit()
    reloaded = _reload_reference(db, ref.id)
    assert reloaded.analyses
    return serialize_analysis(reloaded.analyses[0])
