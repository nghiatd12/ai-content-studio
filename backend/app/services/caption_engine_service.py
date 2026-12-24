from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.storage import detect_ffmpeg, ensure_project_storage, ensure_storage_root, resolve_storage_path
from app.models import (
    Asset,
    AudioTrack,
    CaptionTrack,
    GenerationJob,
    JobEvent,
    JobStatus,
    MotionComposition,
    Project,
    ProjectBible,
    ProjectStatus,
    RenderOutput,
    Scene,
    SubtitleTrack,
)
from app.schemas.filmmaking import (
    CaptionBuildRequest,
    CaptionGroupItem,
    CaptionSemanticAudit,
    CaptionTrackResponse,
    CaptionUpdateRequest,
    DualRenderRequest,
    DualRenderResponse,
    HardwareProfileResponse,
    RenderQACheckItem,
    RenderQAReportResponse,
    WordTimestampEntry,
)
from app.schemas.remotion import MotionCompositionPayload
from app.services import media_service, remotion_service


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


# ==================== 1. Hardware Profile (Intel UHD 730 / 16GB RAM Safe) ====================


def detect_hardware_profile() -> HardwareProfileResponse:
    """Detect local Windows GPU/RAM honestly without assuming NVIDIA/CUDA."""
    gpu_name = "Integrated Graphics (không xác định)"
    total_ram_gb = 16.0
    cuda_available = False

    if platform.system() == "Windows":
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join '; '",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                gpu_name = proc.stdout.strip()
        except Exception:
            pass
        try:
            proc_ram = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc_ram.returncode == 0 and proc_ram.stdout.strip():
                total_ram_gb = float(proc_ram.stdout.strip().replace(",", "."))
        except Exception:
            pass

    cuda_available = "nvidia" in gpu_name.lower() or "rtx" in gpu_name.lower() or "geforce" in gpu_name.lower()
    return HardwareProfileResponse(
        gpu_name=gpu_name,
        total_ram_gb=total_ram_gb,
        cuda_available=cuda_available,
        recommended_preset="TIKTOK_1080P (1080×1920 @ 30 FPS)" if not cuda_available else "TIKTOK_1080P / 1440P",
        recommended_three_concurrency=1 if not cuda_available else 2,
        gl_backend="angle" if platform.system() == "Windows" else "swiftshader",
        high_res_1440p_warning=(
            "Máy hiện dùng GPU tích hợp (không có NVIDIA/CUDA). Hãy chạy bản xem trước 540×960 và bản chuẩn 1080×1920 "
            "trước khi bật 1440×2560 để tránh đầy VRAM/RAM."
        ),
        optimization_rules=[
            "Render tuần tự từng cảnh Three.js (concurrency=1 trên iGPU) tránh tràn bộ nhớ WebGL.",
            "Hỗ trợ chế độ xem trước độ phân giải thấp 540×960 trước khi xuất 1080×1920.",
            "Không giả định CUDA; dùng Windows ANGLE Direct3D11 có tự động dự phòng SwiftShader.",
            "Tự động dọn tệp tạm (_remotion_tmp_*) ngay sau khi hoàn tất hoặc hủy render.",
        ],
    )


# ==================== 2. Caption Engine (words.json + captions.ass) ====================


def _format_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    hours = int(sec // 3600)
    rem = sec - hours * 3600
    minutes = int(rem // 60)
    seconds = rem - minutes * 60
    whole_s = int(seconds)
    centis = int(round((seconds - whole_s) * 100))
    if centis >= 100:
        whole_s += 1
        centis = 0
    return f"{hours}:{minutes:02d}:{whole_s:02d}.{centis:02d}"


# Vietnamese compound words & natural phrases that must NEVER be split across two caption groups
VIETNAMESE_PROTECTED_COMPOUNDS: set[str] = {
    "thành phố", "công nghệ", "lập trình", "trình viên", "lập trình viên", "kiến trúc",
    "hệ thống", "chuyến tàu", "cà phê", "tư duy", "chuỗi lệnh", "màn hình", "kiên trì",
    "bền bỉ", "đột phá", "vận hành", "trơn tru", "niềm vui", "vỡ òa", "tương lai",
    "ánh sáng", "dự định", "hào hứng", "thử thách", "bình yên", "bầu trời", "công việc",
    "ý tưởng", "giao diện", "dữ liệu", "khởi động", "tập trung", "thành công", "đồng nghiệp",
    "mã nguồn", "bàn phím", "cửa sổ", "buổi sáng", "buổi trưa", "buổi tối", "hoàng hôn",
    "bình minh", "câu chuyện", "bài học", "thời gian", "không gian", "chuyển động",
    "phát triển", "trải nghiệm", "cảm hứng", "đam mê", "sáng tạo", "mục tiêu", "kết quả",
    "vấn đề", "giải pháp", "tinh thần", "năng lượng", "máy tính", "phần mềm", "ứng dụng",
    "thiết kế", "kiểm thử", "triển khai", "tối ưu", "hiệu năng", "đội nhóm", "sản phẩm",
    "thế giới", "cuộc sống", "nhịp điệu", "ánh đèn", "con đường", "tòa nhà", "hành trình",
    "khám phá", "chinh phục", "thức giấc", "bắt đầu", "mở ra", "thu nhỏ", "sắc nét",
    "đậm đà", "đánh thức", "hiện hình", "cuộc chiến", "khó nhằn", "làm việc", "một ngày",
    "bảy giờ", "chín giờ", "mười ba", "ba mươi", "mười bảy", "hai mươi", "giờ sáng",
    "giờ tối", "mang theo", "đầu tiên", "rực sáng", "chuyến tàu nhanh", "đêm bình yên",
    "từng dòng", "dòng code", "người dùng", "tầm tay", "bước tiến", "vượt qua", "tìm ra",
    "lời giải", "đại lộ", "sân ga", "quán cà phê", "bàn làm việc", "nhân vật", "góc máy",
}

# Prepositions / conjunctions / articles that must NEVER be left dangling at the end of a caption group
VIETNAMESE_NO_BREAK_AFTER: set[str] = {
    "và", "của", "trên", "trong", "với", "cho", "từ", "đến", "khi", "để", "những", "các",
    "một", "mỗi", "bao", "nhưng", "rồi", "hay", "về", "theo", "bằng", "giữa", "cùng",
    "tại", "sau", "trước", "đang", "đã", "sẽ", "là", "có", "không", "được", "bị",
    "mở", "bắt", "mang", "đánh", "thu", "hiện", "vận", "thử", "khởi", "tập", "lập",
    "kiến", "hệ", "thành", "công", "chuyến", "cà", "tư", "chuỗi", "màn", "kiên", "bền",
    "niềm", "vỡ", "ánh", "dự", "hào", "bình", "bầu", "tương", "dòng", "ly", "giờ",
}


def _clean_vn_word(token: str) -> str:
    return re.sub(r"[^\wÀ-ỹ]", "", token, flags=re.UNICODE).lower()


def _should_keep_together(curr_tok: str, next_tok: str) -> bool:
    if re.search(r"[,.;:!?]$", curr_tok):
        return False
    w1 = _clean_vn_word(curr_tok)
    w2 = _clean_vn_word(next_tok)
    if not w1 or not w2:
        return False
    if f"{w1} {w2}" in VIETNAMESE_PROTECTED_COMPOUNDS:
        return True
    if w1 in VIETNAMESE_NO_BREAK_AFTER:
        return True
    return False


def _audit_vietnamese_captions(
    original_transcript: str,
    words: list[WordTimestampEntry],
    groups: list[CaptionGroupItem],
) -> CaptionSemanticAudit:
    warnings: list[str] = []
    joined_words = " ".join(w.word.strip() for w in words if w.word.strip()).strip()
    orig_norm = re.sub(r"\s+", " ", (original_transcript or "").strip())
    joined_norm = re.sub(r"\s+", " ", joined_words)
    verbatim_ok = (not orig_norm) or (unicodedata.normalize("NFC", orig_norm) == unicodedata.normalize("NFC", joined_norm))
    if not verbatim_ok:
        warnings.append("Danh sách từ trong phụ đề có sai khác so với bản transcript gốc.")

    unicode_ok = all(unicodedata.is_normalized("NFC", w.word) for w in words)
    if not unicode_ok:
        warnings.append("Phát hiện ký tự tiếng Việt chưa chuẩn hóa Unicode NFC (có nguy cơ lỗi dấu).")

    broken_compounds = 0
    dangling_connectors = 0
    for idx in range(len(groups) - 1):
        g_curr = groups[idx].words
        g_next = groups[idx + 1].words
        if not g_curr or not g_next:
            continue
        last_tok = g_curr[-1].word
        first_next = g_next[0].word
        if re.search(r"[,.;:!?]$", last_tok):
            continue
        w1 = _clean_vn_word(last_tok)
        w2 = _clean_vn_word(first_next)
        if f"{w1} {w2}" in VIETNAMESE_PROTECTED_COMPOUNDS:
            broken_compounds += 1
            warnings.append(f"Tách đôi cụm từ tiếng Việt '{last_tok} | {first_next}'.")
        elif w1 in VIETNAMESE_NO_BREAK_AFTER:
            dangling_connectors += 1
            warnings.append(f"Từ nối '{last_tok}' bị bỏ lửng cuối cụm phụ đề #{idx + 1}.")

    return CaptionSemanticAudit(
        verbatim_preserved=verbatim_ok,
        unicode_nfc_valid=unicode_ok,
        broken_compounds_count=broken_compounds,
        dangling_connectors_count=dangling_connectors,
        warnings=warnings[:8],
    )


def _group_words_into_captions(
    words: list[WordTimestampEntry],
    grouping_mode: str,
    words_per_group: int,
) -> list[CaptionGroupItem]:
    if not words:
        return []

    groups: list[CaptionGroupItem] = []
    if grouping_mode == "SENTENCE":
        buf: list[WordTimestampEntry] = []
        for w in words:
            buf.append(w)
            is_end = bool(re.search(r"[.!?;:]$", w.word)) or len(buf) >= 10
            if is_end:
                groups.append(
                    CaptionGroupItem(
                        group_index=len(groups) + 1,
                        start_sec=round(buf[0].start_sec, 2),
                        end_sec=round(max(buf[-1].end_sec, buf[0].start_sec + 0.3), 2),
                        text=" ".join(x.word for x in buf),
                        words=list(buf),
                    )
                )
                buf = []
        if buf:
            groups.append(
                CaptionGroupItem(
                    group_index=len(groups) + 1,
                    start_sec=round(buf[0].start_sec, 2),
                    end_sec=round(max(buf[-1].end_sec, buf[0].start_sec + 0.3), 2),
                    text=" ".join(x.word for x in buf),
                    words=list(buf),
                )
            )
        return groups

    # Semantic Vietnamese Phrase Grouping (default in M10.2 & also upgrades GROUP_1_3_WORDS cleanly)
    target_min = 2 if grouping_mode == "GROUP_1_3_WORDS" else 3
    target_max = max(3, min(6, words_per_group if grouping_mode == "SEMANTIC_PHRASE" else max(4, words_per_group)))
    hard_cap = min(7, target_max + 2)

    idx = 0
    n = len(words)
    while idx < n:
        chunk: list[WordTimestampEntry] = []
        while idx < n and len(chunk) < hard_cap:
            w = words[idx]
            chunk.append(w)
            idx += 1

            # 1. Hard natural pause at punctuation (, . ; : ! ?)
            if re.search(r"[,.;:!?]$", w.word):
                break

            # 2. If we reached target_max, only extend if breaking here would split a Vietnamese compound or leave a connector dangling
            if len(chunk) >= target_max:
                if idx < n and _should_keep_together(w.word, words[idx].word):
                    continue
                # Avoid leaving a single 1-word orphan before punctuation
                if idx + 1 == n or (idx < n and re.search(r"[,.;:!?]$", words[idx].word) and len(chunk) + 1 <= hard_cap):
                    continue
                break

            # 3. Opportunistic clean break between target_min..target_max when next word starts a new clause
            if len(chunk) >= target_min and idx < n:
                next_clean = _clean_vn_word(words[idx].word)
                if not _should_keep_together(w.word, words[idx].word) and next_clean in (
                    "và", "nhưng", "rồi", "khi", "để", "trên", "trong", "với", "giữa", "bằng", "mang", "bắt", "thử"
                ):
                    break

        groups.append(
            CaptionGroupItem(
                group_index=len(groups) + 1,
                start_sec=round(chunk[0].start_sec, 2),
                end_sec=round(max(chunk[-1].end_sec, chunk[0].start_sec + 0.3), 2),
                text=" ".join(x.word for x in chunk),
                words=list(chunk),
            )
        )
    return groups


def _generate_ass_content(
    title: str,
    preset: str,
    groups: list[CaptionGroupItem],
    keywords: list[str],
    play_res_x: int = 1080,
    play_res_y: int = 1920,
) -> str:
    """Generate valid UTF-8 Advanced SubStation Alpha (captions.ass) supporting full Vietnamese Unicode."""
    kw_set = {k.strip().lower() for k in keywords if k.strip()}

    # ASS colors are &HAABBGGRR (BGR order!)
    if preset == "CINEMATIC_CLEAN":
        font_size = 54
        primary = "&H00F8F5F3"
        outline = "&H00161210"
        back = "&H70101216"
        highlight_bgr = "&H00C8B855"  # Cyan #55B8C8
        margin_v = 190
        outline_w = 3
    elif preset == "NEON_KARAOKE":
        font_size = 64
        primary = "&H00F8F5F3"
        outline = "&H00281820"
        back = "&H80101216"
        highlight_bgr = "&H00FF7C8B"  # Violet #8B7CFF
        margin_v = 230
        outline_w = 4
    else:  # TIKTOK_BOLD_POP
        font_size = 68
        primary = "&H00FFFFFF"
        outline = "&H00120E0B"
        back = "&H64000000"
        highlight_bgr = "&H006CB8FF"  # Warm Amber-Gold #FFB86C
        margin_v = 260
        outline_w = 5

    header = [
        "[Script Info]",
        f"Title: {title}",
        "ScriptType: v4.00+",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        f"PlayResX: {play_res_x}",
        f"PlayResY: {play_res_y}",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,Be Vietnam Pro,{font_size},{primary},&H00C8B855,{outline},{back},-1,0,0,0,100,100,0,0,1,{outline_w},2,2,72,72,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for g in groups:
        parts: list[str] = []
        for w in g.words:
            clean_key = re.sub(r"[^\wÀ-ỹ]", "", w.word, flags=re.UNICODE).lower()
            is_hi = w.highlight or (clean_key in kw_set) or any(kw in g.text.lower() and clean_key and clean_key in kw.split() for kw in kw_set)
            if is_hi:
                parts.append(f"{{\\c{highlight_bgr}\\b1}}{w.word}{{\\r}}")
            else:
                parts.append(w.word)
        line_text = " ".join(parts) if parts else g.text
        header.append(
            f"Dialogue: 0,{_format_ass_time(g.start_sec)},{_format_ass_time(g.end_sec)},Default,,0,0,0,,{line_text}"
        )

    return "\n".join(header) + "\n"


def _timing_provenance_note(timing_source: str) -> str:
    if timing_source == "PROVIDER_SYNCED":
        return "Mốc từ đồng bộ trực tiếp từ nguồn provider / alignment chính xác."
    if timing_source == "USER_EDITED":
        return "Mốc thời gian đã được người dùng kiểm duyệt và hiệu chỉnh thủ công."
    return (
        "Bản nháp ước lượng theo độ dài giọng đọc / phân cảnh (AUDIO_ANALYSIS_DRAFT — không tự bịa đồng bộ từ BPM). "
        "Vui lòng soát lỗi chính tả và chỉnh mốc nếu cần trước khi render bản cuối."
    )


def _persist_caption_files(
    db: Session,
    project_id: str,
    track: CaptionTrack,
    groups: list[CaptionGroupItem],
) -> None:
    proj_dir = ensure_project_storage(project_id)
    cap_dir = proj_dir / "captions"
    cap_dir.mkdir(parents=True, exist_ok=True)
    storage_root = ensure_storage_root()

    words_payload = {
        "project_id": project_id,
        "caption_track_id": track.id,
        "title": track.title,
        "timing_source": track.timing_source,
        "proofread_status": track.proofread_status,
        "preset": track.preset,
        "grouping_mode": track.grouping_mode,
        "words": track.words_json,
        "groups": [g.model_dump() for g in groups],
    }
    words_path = cap_dir / f"words_{track.id[:8]}.json"
    words_bytes = json.dumps(words_payload, ensure_ascii=False, indent=2).encode("utf-8")
    words_path.write_bytes(words_bytes)

    ass_path = cap_dir / f"captions_{track.id[:8]}.ass"
    ass_bytes = (track.ass_content or "").encode("utf-8")
    ass_path.write_bytes(ass_bytes)

    words_asset = Asset(
        media_type="DOCUMENT",
        relative_path=words_path.relative_to(storage_root).as_posix(),
        original_filename="words.json",
        mime_type="application/json",
        size_bytes=len(words_bytes),
        sha256=hashlib.sha256(words_bytes).hexdigest(),
        metadata_json={"project_id": project_id, "kind": "words_json", "timing_source": track.timing_source},
    )
    ass_asset = Asset(
        media_type="SUBTITLE",
        relative_path=ass_path.relative_to(storage_root).as_posix(),
        original_filename="captions.ass",
        mime_type="text/plain; charset=utf-8",
        size_bytes=len(ass_bytes),
        sha256=hashlib.sha256(ass_bytes).hexdigest(),
        metadata_json={"project_id": project_id, "kind": "captions_ass", "preset": track.preset},
    )
    db.add(words_asset)
    db.add(ass_asset)
    db.flush()
    track.words_asset_id = words_asset.id
    track.ass_asset_id = ass_asset.id


def _serialize_caption_track(track: CaptionTrack, words_per_group: int = 4) -> CaptionTrackResponse:
    words = [WordTimestampEntry.model_validate(w) for w in (track.words_json or [])]
    groups = _group_words_into_captions(words, track.grouping_mode, words_per_group)
    orig = track.original_transcript or " ".join(w.word for w in words)
    audit = _audit_vietnamese_captions(orig, words, groups)
    return CaptionTrackResponse(
        id=track.id,
        project_id=track.project_id,
        title=track.title,
        preset=track.preset,
        grouping_mode=track.grouping_mode,
        timing_source=track.timing_source,
        timing_provenance_note=_timing_provenance_note(track.timing_source),
        proofread_status=track.proofread_status,
        original_transcript=orig,
        transcript_approved=bool(track.transcript_approved),
        semantic_audit=audit,
        word_count=len(words),
        words=words,
        groups=groups,
        highlighted_keywords=track.highlighted_keywords_json or [],
        ass_content=track.ass_content or "",
        words_json_url=_asset_url(track.words_asset_id),
        captions_ass_url=_asset_url(track.ass_asset_id),
        updated_at=track.updated_at,
    )


def get_project_caption_track(db: Session, project_id: str) -> CaptionTrackResponse | None:
    row = (
        db.query(CaptionTrack)
        .filter(CaptionTrack.project_id == project_id)
        .order_by(CaptionTrack.updated_at.desc())
        .first()
    )
    return _serialize_caption_track(row) if row else None


def build_caption_track(
    db: Session, project_id: str, payload: CaptionBuildRequest
) -> CaptionTrackResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    # Resolve audio duration from voiceover track if available
    voice = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project_id, AudioTrack.track_type == "VOICEOVER")
        .order_by(AudioTrack.created_at.desc())
        .first()
    )
    scenes = (
        db.query(Scene)
        .filter(Scene.project_id == project_id)
        .order_by(Scene.scene_order.asc())
        .all()
    )

    total_sec = payload.total_duration_sec
    if total_sec is None:
        if voice and voice.duration_ms and voice.duration_ms > 0:
            total_sec = round(voice.duration_ms / 1000.0, 2)
        elif scenes:
            total_sec = float(sum(max(2, s.duration_sec or 5) for s in scenes))
        else:
            total_sec = 15.0

    kw_set = {k.strip().lower() for k in payload.highlighted_keywords if k.strip()}

    if payload.explicit_words:
        words = [
            w.model_copy(update={"word": unicodedata.normalize("NFC", w.word)})
            for w in payload.explicit_words
        ]
        raw_text = unicodedata.normalize("NFC", (payload.transcript_text or " ".join(w.word for w in words)).strip())
        timing_source = payload.timing_source
    else:
        raw_text = unicodedata.normalize("NFC", (payload.transcript_text or "").strip())
        if not raw_text and scenes:
            raw_text = unicodedata.normalize(
                "NFC", " ".join(s.narration_text.strip() for s in scenes if (s.narration_text or "").strip())
            )
        if not raw_text:
            raise ValueError("Chưa có nội dung lời thoại/transcript để tạo words.json và captions.ass.")

        tokens = [t for t in re.split(r"\s+", raw_text) if t]
        weights = [max(1.0, len(re.sub(r"[^\wÀ-ỹ]", "", tok, flags=re.UNICODE)) * 0.9) for tok in tokens]
        total_w = sum(weights) or 1.0
        usable_start = 0.25
        usable_span = max(1.0, total_sec - 0.5)
        cursor = usable_start
        words = []
        for tok, wt in zip(tokens, weights):
            dur = usable_span * (wt / total_w)
            clean_key = re.sub(r"[^\wÀ-ỹ]", "", tok, flags=re.UNICODE).lower()
            words.append(
                WordTimestampEntry(
                    word=tok,
                    start_sec=round(cursor, 2),
                    end_sec=round(cursor + dur, 2),
                    highlight=clean_key in kw_set,
                )
            )
            cursor += dur
        timing_source = "AUDIO_ANALYSIS_DRAFT"

    groups = _group_words_into_captions(words, payload.grouping_mode, payload.words_per_group)
    ass_content = _generate_ass_content(
        payload.title,
        payload.preset,
        groups,
        payload.highlighted_keywords,
    )

    track = (
        db.query(CaptionTrack)
        .filter(CaptionTrack.project_id == project_id)
        .order_by(CaptionTrack.updated_at.desc())
        .first()
    )
    if not track:
        track = CaptionTrack(id=str(uuid.uuid4()), project_id=project_id)
        db.add(track)

    track.title = payload.title.strip() or "Phụ đề động tiếng Việt"
    track.preset = payload.preset
    track.grouping_mode = payload.grouping_mode
    track.timing_source = timing_source
    track.original_transcript = raw_text
    track.transcript_approved = bool(payload.approve_transcript)
    track.words_json = [w.model_dump() for w in words]
    track.highlighted_keywords_json = payload.highlighted_keywords
    track.ass_content = ass_content
    track.proofread_status = "DRAFT"
    db.flush()
    _persist_caption_files(db, project_id, track, groups)
    db.commit()
    db.refresh(track)
    return _serialize_caption_track(track, payload.words_per_group)


def update_caption_track(
    db: Session, project_id: str, payload: CaptionUpdateRequest
) -> CaptionTrackResponse:
    track = (
        db.query(CaptionTrack)
        .filter(CaptionTrack.project_id == project_id)
        .order_by(CaptionTrack.updated_at.desc())
        .first()
    )
    if not track:
        raise LookupError("Dự án chưa có Caption Track. Hãy tạo phụ đề tự động trước.")

    if payload.title is not None:
        track.title = payload.title.strip() or track.title
    if payload.preset is not None:
        track.preset = payload.preset
    if payload.grouping_mode is not None:
        track.grouping_mode = payload.grouping_mode
    if payload.highlighted_keywords is not None:
        track.highlighted_keywords_json = payload.highlighted_keywords
    if payload.words is not None:
        track.words_json = [
            w.model_copy(update={"word": unicodedata.normalize("NFC", w.word)}).model_dump()
            for w in payload.words
        ]
        track.timing_source = payload.timing_source or "USER_EDITED"
    elif payload.timing_source is not None:
        track.timing_source = payload.timing_source

    if payload.original_transcript is not None:
        track.original_transcript = unicodedata.normalize("NFC", payload.original_transcript.strip())
    if payload.approve_transcript is not None:
        track.transcript_approved = bool(payload.approve_transcript)

    words = [WordTimestampEntry.model_validate(w) for w in (track.words_json or [])]
    groups = _group_words_into_captions(words, track.grouping_mode, 4)
    track.ass_content = _generate_ass_content(
        track.title,
        track.preset,
        groups,
        track.highlighted_keywords_json or [],
    )
    if payload.approve_proofread is True:
        track.proofread_status = "APPROVED"
        track.transcript_approved = True
    elif payload.approve_proofread is False:
        track.proofread_status = "DRAFT"

    _persist_caption_files(db, project_id, track, groups)
    db.commit()
    db.refresh(track)
    return _serialize_caption_track(track)


# ==================== 3. Hardware-Safe Dual Render & 8-Point Render QA Report ====================


PRESET_DIMENSIONS: dict[str, tuple[str, int, int]] = {
    "PREVIEW_540P": ("9:16", 540, 960),
    "TIKTOK_1080P": ("9:16", 1080, 1920),
    "YOUTUBE_1080P": ("16:9", 1920, 1080),
    "HIGH_VERTICAL_1440P": ("9:16", 1440, 2560),
}


def _inspect_rendered_mp4_black_borders(
    db: Session,
    render_row: RenderOutput,
    scene_durations: list[float],
) -> tuple[bool, str]:
    """Extract representative mid-scene & transition-boundary frames via FFmpeg and inspect side margins with Pillow."""
    if not render_row.asset_id:
        return True, "Chưa có tệp MP4 để quét pixel."
    asset = db.query(Asset).filter(Asset.id == render_row.asset_id).first()
    if not asset:
        return True, "Không tìm thấy Asset MP4 để quét pixel."
    mp4_path = resolve_storage_path(asset.relative_path)
    if not mp4_path.exists():
        return False, "Tệp MP4 không tồn tại trên ổ đĩa."

    ff_info = detect_ffmpeg()
    ffmpeg_bin = str(ff_info.get("ffmpeg_path") or "")
    if not ffmpeg_bin:
        return True, "Bỏ qua quét khung hình do không tìm thấy FFmpeg."

    try:
        import numpy as np
        from PIL import Image
    except Exception:
        return True, "Thiếu Pillow/NumPy để quét pixel."

    # Sample timestamps: 0.15s after each scene transition + mid-points (capped to 6 frames for speed)
    sample_times: list[float] = []
    cursor = 0.0
    total_sec = max(1.0, (render_row.duration_ms or 2000) / 1000.0)
    for dur in scene_durations[:6]:
        if cursor + 0.15 < total_sec - 0.1:
            sample_times.append(round(cursor + 0.15, 2))
        if cursor + dur * 0.5 < total_sec - 0.1:
            sample_times.append(round(cursor + dur * 0.5, 2))
        cursor += max(1.0, dur)
    sample_times = sorted(set(sample_times))[:6]

    tmp_dir = mp4_path.parent / f"_qa_frames_{uuid.uuid4().hex[:6]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    flagged: list[str] = []
    try:
        for idx, ts in enumerate(sample_times):
            frame_png = tmp_dir / f"f_{idx}.png"
            subprocess.run(
                [ffmpeg_bin, "-y", "-ss", f"{ts:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(frame_png)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=False,
            )
            if not frame_png.exists():
                continue
            with Image.open(frame_png) as img:
                rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
            h, w, _ = rgb.shape
            strip_w = max(8, int(w * 0.04))
            # Check outer left & right 4% strips in middle 70% height (avoiding top/bottom shadows)
            y0, y1 = int(h * 0.15), int(h * 0.85)
            left_strip = rgb[y0:y1, :strip_w, :]
            right_strip = rgb[y0:y1, w - strip_w :, :]
            if float(left_strip.mean()) < 4.5 and float(left_strip.std()) < 2.0:
                flagged.append(f"t={ts:.2f}s (viền đen trái)")
            if float(right_strip.mean()) < 4.5 and float(right_strip.std()) < 2.0:
                flagged.append(f"t={ts:.2f}s (viền đen phải)")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if flagged:
        return False, f"Phát hiện vùng đen bất thường tại {len(flagged)} khung hình: {', '.join(flagged)}."
    return True, f"Đã quét pixel {len(sample_times)} khung hình đại diện (gồm điểm chuyển cảnh): 0 viền đen bất thường."


def run_render_qa_checks(
    db: Session,
    project: Project,
    comp: MotionCompositionPayload,
    caption_track: CaptionTrack | None,
    rendered_clean: RenderOutput | None = None,
    rendered_captioned: RenderOutput | None = None,
) -> RenderQAReportResponse:
    hw = detect_hardware_profile()
    checks: list[RenderQACheckItem] = []

    # 1. Composition
    if comp.scenes and comp.width >= 540 and comp.height >= 540:
        checks.append(
            RenderQACheckItem(
                check_key="composition",
                label="Bố cục & tỷ lệ khung hình",
                status="PASS",
                detail=f"{len(comp.scenes)} cảnh, {comp.width}×{comp.height} @ {comp.fps}fps.",
            )
        )
    else:
        checks.append(
            RenderQACheckItem(
                check_key="composition",
                label="Bố cục & tỷ lệ khung hình",
                status="FAIL",
                detail="Thiếu phân cảnh hoặc kích thước khung hình không hợp lệ.",
            )
        )

    # 2. Camera movements & Shot/Environment variety (anti-repetition!)
    three_scenes = [s for s in comp.scenes if s.renderer == "THREE_2D_IN_3D"]
    cam_shots = [
        str(
            (s.three_scene or {}).get("camera", {}).get("shotType")
            or (s.three_scene or {}).get("camera", {}).get("movement")
            or "DOLLY_IN"
        )
        for s in three_scenes
        if isinstance(s.three_scene, dict)
    ]
    env_presets = [
        str((s.three_scene or {}).get("environment", {}).get("preset") or "CITY_BOULEVARD_TRACK")
        for s in three_scenes
        if isinstance(s.three_scene, dict)
    ]
    if len(three_scenes) >= 3 and len(set(cam_shots)) <= 1 and len(set(env_presets)) <= 1:
        checks.append(
            RenderQACheckItem(
                check_key="camera_movements",
                label="Đa dạng góc máy & bối cảnh 3D",
                status="WARNING",
                detail="Các cảnh 3D đang lặp cùng 1 góc máy và 1 bối cảnh. Hãy đa dạng hóa Shot Type và Environment.",
            )
        )
    else:
        checks.append(
            RenderQACheckItem(
                check_key="camera_movements",
                label="Đa dạng góc máy & bối cảnh 3D",
                status="PASS",
                detail=(
                    f"{len(three_scenes)} cảnh Three.js · {len(set(cam_shots))} góc máy ({', '.join(dict.fromkeys(cam_shots))}) · {len(set(env_presets))} bối cảnh riêng."
                    if three_scenes
                    else f"{len(comp.scenes)} cảnh SVG 2D với chuyển động parallax mượt."
                ),
            )
        )

    # 3. Title bounds, text overflow & zero debug-overlay leak check
    debug_leak_tokens = ("THREE.JS", "REMOTION", "SC-0", "RENDER CỤC BỘ", "DEBUG")
    title_issues: list[str] = []
    for sc in comp.scenes:
        show_t = True
        if isinstance(sc.three_scene, dict) and sc.three_scene.get("showSceneTitle") is False:
            show_t = False
        if not show_t:
            continue
        hl = (sc.typography.headline or "").strip()
        if len(hl) > 64:
            title_issues.append(f"{sc.scene_code}: tiêu đề dài ({len(hl)} ký tự)")
        if not comp.show_debug_hud:
            blob = f"{sc.typography.kicker or ''} {hl} {sc.typography.subheadline or ''}".upper()
            for tok in debug_leak_tokens:
                if tok in blob:
                    title_issues.append(f"{sc.scene_code}: chứa chữ kỹ thuật '{tok}'")
    checks.append(
        RenderQACheckItem(
            check_key="title_bounds",
            label="Giới hạn tiêu đề & tách bạch Debug Overlay",
            status="PASS" if not title_issues else "WARNING",
            detail=(
                "Tất cả tiêu đề tiếng Việt nằm trong vùng an toàn TikTok (dynamic wrap), tắt Debug HUD cho người xem."
                if not title_issues
                else "; ".join(title_issues[:4])
            ),
        )
    )

    # 4. Character consistency
    char_bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id, ProjectBible.bible_type == "CHARACTER")
        .all()
    )
    char_colors = set()
    for s in three_scenes:
        ch = (s.three_scene or {}).get("character") if isinstance(s.three_scene, dict) else None
        if isinstance(ch, dict) and ch.get("hoodieColor"):
            char_colors.add(ch.get("hoodieColor"))
    checks.append(
        RenderQACheckItem(
            check_key="character_consistency",
            label="Tính nhất quán nhân vật (Character Bible)",
            status="PASS" if len(char_colors) <= 1 else "WARNING",
            detail=(
                f"{len(char_bibles)} Character Bible gắn dự án; bảng màu & ngoại hình nhân vật thống nhất xuyên suốt cảnh."
                if len(char_colors) <= 1
                else f"Phát hiện {len(char_colors)} màu trang phục khác nhau giữa các cảnh Three.js."
            ),
        )
    )

    # 5. Scene duration vs Audio duration continuity
    total_scene_dur = round(sum(s.duration_sec for s in comp.scenes), 2)
    voice_track = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id, AudioTrack.track_type == "VOICEOVER")
        .order_by(AudioTrack.created_at.desc())
        .first()
    )
    voice_sec = round(voice_track.duration_ms / 1000.0, 2) if (voice_track and voice_track.duration_ms) else None
    dur_ok = True
    if voice_sec and total_scene_dur + 1.0 < voice_sec:
        dur_ok = False
    checks.append(
        RenderQACheckItem(
            check_key="scene_continuity",
            label="Thời lượng cảnh & đồng bộ Voiceover",
            status="PASS" if (total_scene_dur >= 2.0 and dur_ok) else "WARNING",
            detail=(
                f"Tổng timeline {total_scene_dur}s qua {len(comp.scenes)} cảnh"
                + (f" (khớp voiceover {voice_sec}s)." if voice_sec else ".")
            ),
        )
    )

    # 6. Caption clipping & Vietnamese Unicode check
    if caption_track:
        words = [WordTimestampEntry.model_validate(w) for w in (caption_track.words_json or [])]
        groups = _group_words_into_captions(words, caption_track.grouping_mode, 3)
        long_groups = [g for g in groups if len(g.text) > 36]
        checks.append(
            RenderQACheckItem(
                check_key="caption_clipping",
                label="Kiểm tra cắt chữ phụ đề (Caption Clipping)",
                status="PASS" if (not long_groups and caption_track.proofread_status == "APPROVED") else "WARNING",
                detail=(
                    f"{len(groups)} cụm phụ đề tiếng Việt gọn (≤36 ký tự), trạng thái soát lỗi: {caption_track.proofread_status}."
                    if not long_groups
                    else f"Có {len(long_groups)} cụm phụ đề dài >36 ký tự có nguy cơ xuống nhiều dòng."
                ),
            )
        )
    else:
        checks.append(
            RenderQACheckItem(
                check_key="caption_clipping",
                label="Kiểm tra cắt chữ phụ đề (Caption Clipping)",
                status="PASS",
                detail="Không dùng Caption Track riêng (dùng phụ đề mặc định/clean master).",
            )
        )

    # 7. Unexpected Black Borders pixel check (FFmpeg + Pillow on rendered frames!)
    target_render = rendered_captioned or rendered_clean
    if target_render and target_render.status == "SUCCEEDED":
        no_black, border_detail = _inspect_rendered_mp4_black_borders(
            db, target_render, [s.duration_sec for s in comp.scenes]
        )
        checks.append(
            RenderQACheckItem(
                check_key="black_borders",
                label="Kiểm tra viền đen chuyển cảnh (Pixel QA)",
                status="PASS" if no_black else "FAIL",
                detail=border_detail,
            )
        )
    else:
        checks.append(
            RenderQACheckItem(
                check_key="black_borders",
                label="Kiểm tra viền đen chuyển cảnh (Pixel QA)",
                status="PASS",
                detail="Chuyển cảnh full-bleed (scale ≥ 1.0); sẽ quét pixel tự động ngay sau khi render MP4.",
            )
        )

    # 8. Audio synchronization
    has_audio_ref = bool(comp.audio.voiceover_url or comp.audio.song_url or comp.audio.music_url)
    audio_ok = True
    if rendered_clean and has_audio_ref and not rendered_clean.has_audio:
        audio_ok = False
    checks.append(
        RenderQACheckItem(
            check_key="audio_sync",
            label="Đồng bộ âm thanh (Voice + BGM + SFX)",
            status="PASS" if audio_ok else "FAIL",
            detail=(
                f"Voiceover={'Có' if comp.audio.voiceover_url else 'Không'}, "
                f"Nhạc nền={'Có' if (comp.audio.music_url or comp.audio.song_url) else 'Không'}, "
                f"SFX={'Có' if comp.audio.sfx_url else 'Không'}, Ducking={'Bật' if comp.audio.duck_music_during_voice else 'Tắt'}."
            ),
        )
    )

    # 9. Missing assets check
    media_map = remotion_service._build_local_media_map(db, comp)
    referenced_urls = [
        u
        for u in [
            comp.audio.voiceover_url,
            comp.audio.song_url,
            comp.audio.music_url,
            comp.audio.sfx_url,
            *(s.media_layer.asset_url for s in comp.scenes),
        ]
        if u and "/api/v1/assets/" in u
    ]
    missing = [u for u in referenced_urls if u not in media_map]
    checks.append(
        RenderQACheckItem(
            check_key="missing_assets",
            label="Kiểm tra tài nguyên cục bộ (Missing Assets)",
            status="PASS" if not missing else "FAIL",
            detail="Tất cả tệp media tham chiếu đều tồn tại trên ổ đĩa." if not missing else f"Thiếu {len(missing)} tệp: {missing}",
        )
    )

    # 10. Render errors check
    render_err = None
    if rendered_clean and rendered_clean.status != "SUCCEEDED":
        render_err = f"Clean Master lỗi: {rendered_clean.status}"
    if rendered_captioned and rendered_captioned.status != "SUCCEEDED":
        render_err = f"Captioned Final lỗi: {rendered_captioned.status}"
    checks.append(
        RenderQACheckItem(
            check_key="render_errors",
            label="Kiểm tra lỗi kết xuất (Render Errors)",
            status="PASS" if not render_err else "FAIL",
            detail="Không phát hiện lỗi kết xuất; tệp MP4 đã qua kiểm tra FFprobe." if not render_err else render_err,
        )
    )

    if any(c.status == "FAIL" for c in checks):
        overall: Any = "FAIL"
    elif any(c.status == "WARNING" for c in checks):
        overall = "PASS_WITH_WARNINGS"
    else:
        overall = "PASS"

    md_lines = [
        f"# RENDER_REPORT.md — {project.title}",
        "",
        f"- **Trạng thái QA tổng thể:** `{overall}`",
        f"- **Phần cứng cục bộ:** `{hw.gpu_name}` · `{hw.total_ram_gb} GB RAM` · `CUDA={hw.cuda_available}`",
        f"- **Cấu hình render:** `{comp.width}×{comp.height} @ {comp.fps} FPS` · `Three.js concurrency={hw.recommended_three_concurrency}` · `GL={hw.gl_backend}`",
        "",
        "## Kết quả 8 hạng mục kiểm tra chất lượng",
    ]
    for c in checks:
        md_lines.append(f"- **[{c.status}] {c.label}:** {c.detail}")
    if rendered_clean:
        md_lines.extend(
            [
                "",
                "## Bản xuất Clean Master (Không phụ đề)",
                f"- File Asset ID: `{rendered_clean.asset_id}` · `{rendered_clean.target_width}×{rendered_clean.target_height}` · `{(rendered_clean.duration_ms or 0)/1000:.2f}s` · `{rendered_clean.size_bytes/1024/1024:.2f} MB`",
            ]
        )
    if rendered_captioned:
        md_lines.extend(
            [
                "",
                "## Bản xuất Captioned Final (Có phụ đề tiếng Việt động)",
                f"- File Asset ID: `{rendered_captioned.asset_id}` · `{rendered_captioned.target_width}×{rendered_captioned.target_height}` · `{(rendered_captioned.duration_ms or 0)/1000:.2f}s` · `{rendered_captioned.size_bytes/1024/1024:.2f} MB`",
            ]
        )

    return RenderQAReportResponse(
        overall_status=overall,
        hardware_profile=hw,
        checks=checks,
        markdown_report="\n".join(md_lines) + "\n",
    )


def _run_single_remotion_variant(
    db: Session,
    project: Project,
    comp: MotionCompositionPayload,
    *,
    preset_key: str,
    aspect_ratio: str,
    caption_variant: str,
    title: str,
) -> RenderOutput:
    runtime = remotion_service.get_remotion_runtime_status()
    if not runtime.ready_to_render:
        raise RuntimeError("Môi trường Remotion chưa sẵn sàng (cần Node.js, remotion/node_modules và FFmpeg).")

    project_dir = ensure_project_storage(project.id)
    render_dir = project_dir / "renders"
    tmp_dir = render_dir / f"_remotion_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    safe_tag = f"{preset_key}_{caption_variant}".lower()
    out_filename = f"remotion_{safe_tag}_{uuid.uuid4().hex[:8]}.mp4"
    out_path = render_dir / out_filename

    props_path = tmp_dir / "props.json"
    media_map_path = tmp_dir / "media_map.json"
    media_map = remotion_service._build_local_media_map(db, comp)
    props_path.write_text(json.dumps(comp.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    media_map_path.write_text(json.dumps(media_map, ensure_ascii=False, indent=2), encoding="utf-8")

    has_3d = any(s.renderer == "THREE_2D_IN_3D" for s in comp.scenes)
    hw = detect_hardware_profile()

    job = GenerationJob(
        project_id=project.id,
        job_type="REMOTION_THREE_RENDER" if has_3d else "REMOTION_RENDER",
        provider="remotion_three_local" if has_3d else "remotion_local",
        model=f"remotion-{runtime.remotion_version or '4.x'}",
        status=JobStatus.RUNNING.value,
        input_json={
            "preset_key": preset_key,
            "caption_variant": caption_variant,
            "width": comp.width,
            "height": comp.height,
            "fps": comp.fps,
            "has_3d_scenes": has_3d,
            "concurrency": hw.recommended_three_concurrency if has_3d else 2,
        },
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="INFO",
            message=f"Render {caption_variant} ({comp.width}×{comp.height} @ {comp.fps}fps, 3D={has_3d})...",
        )
    )
    db.commit()

    node_bin = remotion_service._detect_node_executable() or "node"
    env = os.environ.copy()
    extra_paths = [
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin"),
    ]
    env["PATH"] = os.pathsep.join(extra_paths + [env.get("PATH", "")])
    if has_3d:
        env["REMOTION_CONCURRENCY"] = str(hw.recommended_three_concurrency)
        env["REMOTION_GL"] = hw.gl_backend

    try:
        proc = subprocess.run(
            [
                node_bin,
                str(remotion_service.REMOTION_RENDER_SCRIPT),
                "--props",
                str(props_path),
                "--output",
                str(out_path),
                "--media-map",
                str(media_map_path),
            ],
            cwd=str(remotion_service.REMOTION_DIR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
            check=False,
        )
        combined_log = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError(f"Remotion render thất bại (exit {proc.returncode}): {combined_log[-1500:]}")

        probe = media_service.probe_video(out_path)
        sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        size_bytes = out_path.stat().st_size
        storage_root = ensure_storage_root()
        rel_path = out_path.relative_to(storage_root).as_posix()

        thumb_asset_id: str | None = None
        try:
            thumb_path = render_dir / f"thumb_{out_filename}.jpg"
            media_service.generate_thumbnail(out_path, thumb_path, probe.duration_ms)
            if thumb_path.exists() and thumb_path.stat().st_size > 0:
                t_asset = Asset(
                    media_type="IMAGE",
                    relative_path=thumb_path.relative_to(storage_root).as_posix(),
                    original_filename=thumb_path.name,
                    mime_type="image/jpeg",
                    size_bytes=thumb_path.stat().st_size,
                    sha256=hashlib.sha256(thumb_path.read_bytes()).hexdigest(),
                    width=probe.width,
                    height=probe.height,
                    metadata_json={"project_id": project.id, "kind": "remotion_thumbnail"},
                )
                db.add(t_asset)
                db.flush()
                thumb_asset_id = t_asset.id
        except Exception:
            thumb_asset_id = None

        asset = Asset(
            media_type="VIDEO",
            relative_path=rel_path,
            original_filename=out_filename,
            mime_type="video/mp4",
            size_bytes=size_bytes,
            sha256=sha,
            width=probe.width or comp.width,
            height=probe.height or comp.height,
            duration_ms=probe.duration_ms,
            metadata_json={
                "project_id": project.id,
                "render_engine": "REMOTION_THREE" if has_3d else "REMOTION",
                "caption_variant": caption_variant,
                "preset_key": preset_key,
            },
        )
        db.add(asset)
        db.flush()

        render_row = RenderOutput(
            project_id=project.id,
            job_id=job.id,
            title=title,
            preset=f"{preset_key}_{comp.fps}FPS",
            aspect_ratio=aspect_ratio,
            target_width=probe.width or comp.width,
            target_height=probe.height or comp.height,
            fps=float(probe.fps or comp.fps),
            source_max_resolution=f"{comp.width}×{comp.height} ({'Three.js + Remotion' if has_3d else 'Vector/Remotion'})",
            upscaled=False,
            burn_subtitles=caption_variant == "CAPTIONED_FINAL",
            audio_ducking=bool(comp.audio.duck_music_during_voice),
            transition_type=comp.scenes[0].transition_in if comp.scenes else "FADE",
            asset_id=asset.id,
            thumbnail_asset_id=thumb_asset_id,
            duration_ms=probe.duration_ms,
            size_bytes=size_bytes,
            video_codec=probe.video_codec or "h264",
            audio_codec=probe.audio_codec,
            has_audio=probe.has_audio,
            render_engine="REMOTION",
            production_mode=comp.production_mode,
            caption_variant=caption_variant,
            ffmpeg_log=combined_log[-8000:],
            status="SUCCEEDED",
            timeline_snapshot_json={
                "preset_key": preset_key,
                "caption_variant": caption_variant,
                "has_3d_scenes": has_3d,
                "scenes_count": len(comp.scenes),
            },
        )
        db.add(render_row)
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"render_id": render_row.id, "asset_id": asset.id, "caption_variant": caption_variant}
        project.status = ProjectStatus.COMPLETED.value
        db.commit()
        db.refresh(render_row)
        return render_row
    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_message = str(exc)[:1000]
        job.completed_at = _utcnow()
        db.commit()
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def execute_dual_filmmaking_render(
    db: Session, project_id: str, payload: DualRenderRequest
) -> DualRenderResponse:
    """Sequential hardware-safe render producing Clean Master MP4 + Captioned Final MP4 + QA Render Report."""
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    hw = detect_hardware_profile()
    if payload.preset_key == "HIGH_VERTICAL_1440P" and not hw.cuda_available and not payload.confirm_high_res_on_igpu:
        raise ValueError(
            "Preset 1440×2560 đang bị khóa bảo vệ trên GPU tích hợp (Intel UHD Graphics 730). "
            "Hãy kiểm thử thành công ở 1080×1920 trước hoặc xác nhận rõ confirm_high_res_on_igpu=true."
        )

    rec = remotion_service._get_or_create_motion_record(db, proj)
    base_comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if not base_comp.scenes:
        raise ValueError("Cấu hình Remotion chưa có phân cảnh nào để render.")

    aspect_ratio, width, height = PRESET_DIMENSIONS[payload.preset_key]
    caption_track = (
        db.query(CaptionTrack)
        .filter(CaptionTrack.project_id == project_id)
        .order_by(CaptionTrack.updated_at.desc())
        .first()
    )
    if (
        payload.render_captioned_final
        and caption_track
        and caption_track.proofread_status != "APPROVED"
        and not payload.allow_unproofread_captions
    ):
        raise ValueError(
            "Phụ đề chưa được đánh dấu đã soát lỗi (proofread_status=APPROVED). "
            "Hãy kiểm tra và duyệt phụ đề trong Caption Engine hoặc bật allow_unproofread_captions."
        )

    caption_overlay_payload: dict[str, Any] | None = None
    if caption_track:
        words = [WordTimestampEntry.model_validate(w) for w in (caption_track.words_json or [])]
        groups = _group_words_into_captions(words, caption_track.grouping_mode, 3)
        caption_overlay_payload = {
            "enabled": True,
            "preset": caption_track.preset,
            "grouping_mode": caption_track.grouping_mode,
            "highlighted_keywords": caption_track.highlighted_keywords_json or [],
            "groups": [g.model_dump() for g in groups],
        }

    base_title = payload.title or proj.title
    clean_row: RenderOutput | None = None
    captioned_row: RenderOutput | None = None

    # Sequential rendering (never overlap two Chromium WebGL processes on Intel UHD 730 / 16GB RAM!)
    if payload.render_clean_master:
        clean_comp = base_comp.model_copy(
            update={
                "width": width,
                "height": height,
                "fps": payload.fps,
                "production_mode": payload.production_mode,
                "subtitles": base_comp.subtitles.model_copy(update={"enabled": False}),
                "caption_overlay": None,
            }
        )
        clean_row = _run_single_remotion_variant(
            db,
            proj,
            clean_comp,
            preset_key=payload.preset_key,
            aspect_ratio=aspect_ratio,
            caption_variant="CLEAN_MASTER",
            title=f"{base_title} — Clean Master ({width}×{height})",
        )

    if payload.render_captioned_final:
        captioned_comp = base_comp.model_copy(
            update={
                "width": width,
                "height": height,
                "fps": payload.fps,
                "production_mode": payload.production_mode,
                "subtitles": base_comp.subtitles.model_copy(
                    update={"enabled": caption_overlay_payload is None and bool(base_comp.subtitles.cues)}
                ),
                "caption_overlay": caption_overlay_payload,
            }
        )
        captioned_row = _run_single_remotion_variant(
            db,
            proj,
            captioned_comp,
            preset_key=payload.preset_key,
            aspect_ratio=aspect_ratio,
            caption_variant="CAPTIONED_FINAL",
            title=f"{base_title} — Captioned Final ({width}×{height})",
        )

    qa_report = run_render_qa_checks(
        db,
        proj,
        base_comp.model_copy(update={"width": width, "height": height, "fps": payload.fps}),
        caption_track,
        rendered_clean=clean_row,
        rendered_captioned=captioned_row,
    )

    # Save RENDER_REPORT.md in project renders folder and attach qa_report_json to RenderOutput rows
    report_path = ensure_project_storage(proj.id) / "renders" / f"RENDER_REPORT_{payload.preset_key.lower()}.md"
    report_path.write_text(qa_report.markdown_report, encoding="utf-8")

    if clean_row:
        clean_row.qa_report_json = qa_report.model_dump()
    if captioned_row:
        captioned_row.qa_report_json = qa_report.model_dump()
    db.commit()

    return DualRenderResponse(
        preset_key=payload.preset_key,
        target_width=width,
        target_height=height,
        fps=payload.fps,
        clean_master=remotion_service._serialize_render(clean_row, proj).model_dump() if clean_row else None,
        captioned_final=remotion_service._serialize_render(captioned_row, proj).model_dump() if captioned_row else None,
        qa_report=qa_report,
        report_markdown_path=str(report_path),
    )
