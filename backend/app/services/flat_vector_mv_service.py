from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.storage import build_ffmpeg_subprocess_env, ensure_project_storage, ensure_storage_root
from app.models import (
    Asset,
    AudioTrack,
    CaptionTrack,
    GenerationJob,
    JobEvent,
    JobStatus,
    MotionComposition,
    Project,
    ProjectStatus,
    RenderOutput,
    SongProject,
    StyleBlueprint,
)
from app.schemas.filmmaking import (
    FlatVectorDualAspectRenderRequest,
    FlatVectorDualAspectRenderResponse,
    FlatVectorGenerateRequest,
    FlatVectorLyricSectionInput,
    FlatVectorStylePresetSaveRequest,
)
from app.schemas.remotion import (
    MotionAudioSpec,
    MotionBackdropSpec,
    MotionCompositionPayload,
    MotionHudSpec,
    MotionMediaLayerSpec,
    MotionMusicSyncSpec,
    MotionSceneSpec,
    MotionSubtitleSpec,
    MotionThemeSpec,
    MotionTypographySpec,
    RemotionCompositionRecordResponse,
)
from app.services import caption_engine_service, media_service, remotion_service, scene_review_service
from app.services.render_service import _serialize_render


FLAT_COLOR_CATALOG: list[dict[str, str]] = [
    {"key": "NAVY", "label": "Xanh Navy đậm", "bg": "#131D3B", "text": "#F8FAFC", "accent": "#FFD84D"},
    {"key": "ROYAL_BLUE", "label": "Xanh Hoàng Gia", "bg": "#2146C7", "text": "#FFFFFF", "accent": "#FFD84D"},
    {"key": "YELLOW", "label": "Vàng Rực Rỡ", "bg": "#FFD84D", "text": "#131D3B", "accent": "#FF5A5F"},
    {"key": "CORAL_RED", "label": "Đỏ San Hô", "bg": "#FF5A5F", "text": "#FFFFFF", "accent": "#FFD84D"},
    {"key": "CYAN", "label": "Xanh Cyan Sáng", "bg": "#2EC4D6", "text": "#11182E", "accent": "#FFD84D"},
    {"key": "MINT_GREEN", "label": "Xanh Bạc Hà", "bg": "#5BE3B6", "text": "#111C2D", "accent": "#2146C7"},
    {"key": "PURPLE", "label": "Tím Hiện Đại", "bg": "#7B5CFF", "text": "#FFFFFF", "accent": "#FFD84D"},
    {"key": "ORANGE", "label": "Cam Năng Lượng", "bg": "#FF8A3D", "text": "#131D3B", "accent": "#FFFFFF"},
]

FLAT_ASSET_CATALOG: list[dict[str, str]] = [
    {"kind": "AnimatedTrain", "label": "Đoàn tàu sáng tạo (Motif chính)", "category": "MOTIF"},
    {"kind": "TrainStation", "label": "Nhà ga hiện đại", "category": "ENVIRONMENT"},
    {"kind": "RailwayTrack", "label": "Đường ray chuyển động", "category": "ENVIRONMENT"},
    {"kind": "CityBuildings", "label": "Khối tòa nhà thành phố", "category": "ENVIRONMENT"},
    {"kind": "Moon", "label": "Mặt trăng phẳng", "category": "SKY"},
    {"kind": "Stars", "label": "Vì sao lấp lánh", "category": "SKY"},
    {"kind": "Clouds", "label": "Mây hình học", "category": "SKY"},
    {"kind": "Flowers", "label": "Hoa phẳng cách điệu", "category": "NATURE"},
    {"kind": "Smartphone", "label": "Điện thoại sáng tạo", "category": "TECH"},
    {"kind": "Computer", "label": "Máy tính / Laptop", "category": "TECH"},
    {"kind": "Vehicles", "label": "Phương tiện tương lai", "category": "MOTION"},
    {"kind": "Characters", "label": "Nhân vật phẳng 2D", "category": "CHARACTER"},
    {"kind": "DecorativeShapes", "label": "Hình khối Bauhaus", "category": "GRAPHIC"},
    {"kind": "AnimatedObjects", "label": "Tổ hợp nhiều vật thể động", "category": "COMPOSITE"},
]

FLAT_LAYOUT_CATALOG: list[dict[str, str]] = [
    {"key": "LARGE_TYPO_SMALL_ILLUS", "label": "Chữ lớn + minh họa tinh gọn"},
    {"key": "CENTER_HERO_OBJECT", "label": "Vật thể chính ở trung tâm"},
    {"key": "HORIZONTAL_JOURNEY", "label": "Chuyển động ngang xuyên màn hình"},
    {"key": "SPLIT_COMPOSITION", "label": "Bố cục chia đôi tương phản màu"},
    {"key": "FULL_KINETIC_WORDS", "label": "Toàn màn hình chữ động cỡ lớn"},
    {"key": "MULTI_OBJECT_COLLAGE", "label": "Ghép nhiều hình minh họa động"},
    {"key": "REPEATING_MOTIF_PARADE", "label": "Đoàn diễu hành motif lặp nhịp"},
    {"key": "MINIMALIST_LYRIC", "label": "Lời ca tối giản giàu khoảng thở"},
    {"key": "CHORUS_HIGHLIGHT", "label": "Điệp khúc bùng nổ theo nhịp beat"},
]

FLAT_TYPOGRAPHY_CATALOG: list[dict[str, str]] = [
    {"key": "WordReveal", "label": "Hiện từng từ nảy nhịp"},
    {"key": "CharacterReveal", "label": "Hiện từng ký tự chuẩn dấu Việt"},
    {"key": "LineReveal", "label": "Lộ diện cả dòng mượt mà"},
    {"key": "ScaleIn", "label": "Phóng to theo nhịp trống"},
    {"key": "SlideIn", "label": "Trượt ngang tốc độ cao"},
    {"key": "RotateIn", "label": "Xoay nghiêng giàu năng lượng"},
    {"key": "PopAnimation", "label": "Bật khối nhấn từ khóa"},
    {"key": "TextHighlight", "label": "Quét thanh highlight đồ họa"},
    {"key": "KaraokeText", "label": "Tô màu karaoke theo lời hát"},
    {"key": "WordByWordHighlight", "label": "Nhấn khung từng từ đồng bộ"},
    {"key": "DynamicTextComposition", "label": "Tổ hợp chữ động đa tầng"},
]

FLAT_TRANSITION_CATALOG: list[dict[str, str]] = [
    {"key": "OBJECT_SWEEP", "label": "Quét khối vật thể"},
    {"key": "HORIZONTAL_WIPE", "label": "Gạt ngang khối màu"},
    {"key": "VERTICAL_WIPE", "label": "Gạt dọc khối màu"},
    {"key": "SHAPE_CIRCLE_EXPAND", "label": "Hình tròn đồ họa mở rộng"},
    {"key": "MASK_REVEAL", "label": "Mặt nạ hình học"},
    {"key": "TYPOGRAPHY_ZOOM", "label": "Thu phóng chữ chuyển cảnh"},
    {"key": "MATCH_MOVEMENT", "label": "Nối chuyển động mượt"},
    {"key": "COLOR_TRANSFORM", "label": "Chuyển khối màu theo beat"},
]

PALETTE_BY_KEY = {p["key"]: p for p in FLAT_COLOR_CATALOG}

DEFAULT_SECTION_ORDER: list[dict[str, Any]] = [
    {
        "section_type": "INTRO",
        "label": "MỞ ĐẦU · KHỞI HÀNH",
        "color_key": "NAVY",
        "layout": "HORIZONTAL_JOURNEY",
        "typography_style": "WordReveal",
        "transition": "SHAPE_CIRCLE_EXPAND",
        "duration_sec": 8.0,
        "highlight_words": ["tương lai", "chuyến tàu"],
        "lines": [
            "Khởi hành chuyến tàu ý tưởng giữa bình minh rực sáng",
            "Thành phố tương lai thức giấc theo từng nhịp sắc màu",
        ],
    },
    {
        "section_type": "VERSE",
        "label": "PHIÊN KHÚC 1 · Ý TƯỞNG",
        "color_key": "YELLOW",
        "layout": "LARGE_TYPO_SMALL_ILLUS",
        "typography_style": "SlideIn",
        "transition": "HORIZONTAL_WIPE",
        "duration_sec": 8.0,
        "highlight_words": ["sáng tạo", "nhịp tim"],
        "lines": [
            "Mở khung màn hình mới vẽ nên bao giấc mơ xanh",
            "Từng nét hình học nhỏ ghép thành nhịp tim sáng tạo",
        ],
    },
    {
        "section_type": "PRE_CHORUS",
        "label": "TIỀN ĐIỆP KHÚC · TĂNG TỐC",
        "color_key": "CORAL_RED",
        "layout": "SPLIT_COMPOSITION",
        "typography_style": "PopAnimation",
        "transition": "OBJECT_SWEEP",
        "duration_sec": 8.0,
        "highlight_words": ["tăng tốc", "bứt phá"],
        "lines": [
            "Đèn tín hiệu bật sáng bánh xe tăng tốc băng qua phố",
            "Nâng cao từng giai điệu sẵn sàng cho khoảnh khắc bứt phá",
        ],
    },
    {
        "section_type": "CHORUS",
        "label": "ĐIỆP KHÚC · BÙNG NỔ",
        "color_key": "ROYAL_BLUE",
        "layout": "CHORUS_HIGHLIGHT",
        "typography_style": "WordByWordHighlight",
        "transition": "TYPOGRAPHY_ZOOM",
        "duration_sec": 8.0,
        "highlight_words": ["Hành trình", "tương lai", "rực rỡ"],
        "lines": [
            "Hành trình sáng tạo xuyên qua thành phố tương lai!",
            "Chạm vào sắc màu rực rỡ viết tiếp ước mơ hôm nay!",
        ],
    },
    {
        "section_type": "VERSE",
        "label": "PHIÊN KHÚC 2 · NHỊP SỐNG",
        "color_key": "MINT_GREEN",
        "layout": "MULTI_OBJECT_COLLAGE",
        "typography_style": "TextHighlight",
        "transition": "VERTICAL_WIPE",
        "duration_sec": 8.0,
        "highlight_words": ["kết nối", "năng lượng"],
        "lines": [
            "Từ chiếc điện thoại nhỏ đến những tòa tháp vươn cao",
            "Mỗi người một sắc màu kết nối dòng năng lượng mới",
        ],
    },
    {
        "section_type": "PRE_CHORUS",
        "label": "TIỀN ĐIỆP KHÚC 2 · ĐOÀN TÀU",
        "color_key": "ORANGE",
        "layout": "REPEATING_MOTIF_PARADE",
        "typography_style": "RotateIn",
        "transition": "MATCH_MOVEMENT",
        "duration_sec": 8.0,
        "highlight_words": ["vượt qua", "giới hạn"],
        "lines": [
            "Đoàn tàu ánh sáng lướt êm trên đường ray vô tận",
            "Cùng vượt qua giới hạn vẽ chân trời thật khác biệt",
        ],
    },
    {
        "section_type": "BRIDGE",
        "label": "ĐOẠN CHUYỂN · KHOẢNG LẶNG",
        "color_key": "PURPLE",
        "layout": "MINIMALIST_LYRIC",
        "typography_style": "CharacterReveal",
        "transition": "MASK_REVEAL",
        "duration_sec": 8.0,
        "highlight_words": ["vì sao", "dẫn lối"],
        "lines": [
            "Giữa bầu trời đêm tĩnh lặng ánh trăng soi sáng niềm tin",
            "Hàng ngàn vì sao nhỏ vẫn luôn dẫn lối trái tim mình",
        ],
    },
    {
        "section_type": "CHORUS",
        "label": "ĐIỆP KHÚC CUỐI · THĂNG HOA",
        "color_key": "CYAN",
        "layout": "FULL_KINETIC_WORDS",
        "typography_style": "KaraokeText",
        "transition": "COLOR_TRANSFORM",
        "duration_sec": 8.0,
        "highlight_words": ["sáng tạo", "tỏa sáng"],
        "lines": [
            "Hòa nhịp cùng giai điệu không ngừng sáng tạo mỗi ngày!",
            "Để thành phố tương lai tỏa sáng rực rỡ trong tầm tay!",
        ],
    },
    {
        "section_type": "OUTRO",
        "label": "KẾT KHÚC · CHÂN TRỜI MỚI",
        "color_key": "NAVY",
        "layout": "CENTER_HERO_OBJECT",
        "typography_style": "ScaleIn",
        "transition": "SHAPE_CIRCLE_EXPAND",
        "duration_sec": 8.0,
        "highlight_words": ["tương lai", "bắt đầu"],
        "lines": [
            "Chuyến tàu vẫn lăn bánh hướng về phía chân trời mới",
            "Hành trình sáng tạo của bạn chỉ mới vừa bắt đầu",
        ],
    },
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}/file" if asset_id else None


def get_flat_vector_catalog(db: Session) -> dict[str, Any]:
    blueprints = (
        db.query(StyleBlueprint)
        .order_by(StyleBlueprint.updated_at.desc())
        .all()
    )
    saved_presets: list[dict[str, Any]] = []
    for bp in blueprints:
        bj = bp.blueprint_json or {}
        if bj.get("engine") == "FLAT_VECTOR_MUSIC_VIDEO":
            saved_presets.append(
                {
                    "id": bp.id,
                    "title": bp.title,
                    "version_no": bp.version_no,
                    "approval_status": bp.approval_status,
                    "color_presets": bj.get("color_presets", []),
                    "typography_presets": bj.get("typography_presets", []),
                    "asset_collection": bj.get("asset_collection", []),
                    "scene_templates": bj.get("scene_templates", []),
                    "transition_presets": bj.get("transition_presets", []),
                    "music_sync_settings": bj.get("music_sync_settings", {}),
                    "updated_at": bp.updated_at.isoformat() if bp.updated_at else None,
                }
            )
    return {
        "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
        "supported_aspect_ratios": [
            {"key": "16:9", "label": "MV Ngang YouTube (1920×1080 · 30 FPS)", "width": 1920, "height": 1080, "fps": 30},
            {"key": "9:16", "label": "Video Dọc Social / TikTok (1080×1920 · 30 FPS)", "width": 1080, "height": 1920, "fps": 30},
        ],
        "colors": FLAT_COLOR_CATALOG,
        "assets": FLAT_ASSET_CATALOG,
        "layouts": FLAT_LAYOUT_CATALOG,
        "typography_styles": FLAT_TYPOGRAPHY_CATALOG,
        "transitions": FLAT_TRANSITION_CATALOG,
        "saved_style_presets": saved_presets,
    }


def _build_adaptive_objects_for_layout(
    layout: str,
    color_key: str,
    aspect_ratio: str,
    motif_asset: str = "AnimatedTrain",
    scene_idx: int = 0,
) -> list[dict[str, Any]]:
    """
    Build clean, adaptive flat-vector SVG object arrangements independently for 16:9 and 9:16.
    ZERO cropping — every object's xPct, yPct, and scale adapts to canvas proportions!
    """
    pal = PALETTE_BY_KEY.get(color_key, FLAT_COLOR_CATALOG[1])
    c_accent = pal["accent"]
    c_text = pal["text"]
    is_portrait = aspect_ratio == "9:16"
    s = 0.72 if is_portrait else 0.96

    if layout == "HORIZONTAL_JOURNEY":
        return [
            {"id": f"clouds-{scene_idx}", "kind": "Clouds", "xPct": 22 if is_portrait else 18, "yPct": 12 if is_portrait else 16, "scale": 0.85 * s, "color": "#FFFFFF", "movement": "FLOAT_BOB", "depthLayer": 1},
            {"id": f"stars-{scene_idx}", "kind": "Stars", "xPct": 82, "yPct": 11 if is_portrait else 15, "scale": 0.9 * s, "color": c_accent, "movement": "BEAT_BOUNCE", "depthLayer": 1},
            {"id": f"city-{scene_idx}", "kind": "CityBuildings", "xPct": 50, "yPct": 54 if is_portrait else 55, "scale": (1.15 if is_portrait else 1.55), "color": "#2EC4D6", "secondaryColor": c_accent, "movement": "NONE", "entrance": "SLIDE_UP", "depthLayer": 1},
            {"id": f"track-{scene_idx}", "kind": "RailwayTrack", "xPct": 50, "yPct": 78 if is_portrait else 82, "scale": (1.05 if is_portrait else 1.45), "color": c_text, "secondaryColor": c_accent, "movement": "NONE", "depthLayer": 2},
            {"id": f"motif-{scene_idx}", "kind": motif_asset, "xPct": 50, "yPct": 70 if is_portrait else 71, "scale": 1.05 * s, "color": c_accent, "secondaryColor": "#5BE3B6", "movement": "GLIDE_HORIZONTAL", "direction": "LTR" if scene_idx % 2 == 0 else "RTL", "entrance": "SLIDE_RIGHT", "depthLayer": 3},
        ]

    if layout == "LARGE_TYPO_SMALL_ILLUS":
        if is_portrait:
            return [
                {"id": f"dec-{scene_idx}", "kind": "DecorativeShapes", "xPct": 84, "yPct": 14, "scale": 0.62, "color": c_accent, "secondaryColor": "#FFFFFF", "variant": "DOT_GRID", "movement": "ROTATE_SLOW", "depthLayer": 1},
                {"id": f"char-{scene_idx}", "kind": "Characters", "xPct": 34, "yPct": 75, "scale": 0.95, "color": "#2146C7", "secondaryColor": c_accent, "movement": "BEAT_BOUNCE", "entrance": "POP", "depthLayer": 3},
                {"id": f"comp-{scene_idx}", "kind": "Computer", "xPct": 72, "yPct": 77, "scale": 0.88, "color": "#FF5A5F", "secondaryColor": "#5BE3B6", "movement": "FLOAT_BOB", "entrance": "SLIDE_UP", "depthLayer": 3},
                {"id": f"flw-{scene_idx}", "kind": "Flowers", "xPct": 14, "yPct": 84, "scale": 0.72, "color": "#FF5A5F", "secondaryColor": "#FFFFFF", "movement": "FLOAT_BOB", "depthLayer": 2},
            ]
        return [
            {"id": f"dec-{scene_idx}", "kind": "DecorativeShapes", "xPct": 90, "yPct": 18, "scale": 0.8, "color": c_accent, "secondaryColor": "#FFFFFF", "variant": "RING_BURST", "movement": "ROTATE_SLOW", "depthLayer": 1},
            {"id": f"char-{scene_idx}", "kind": "Characters", "xPct": 74, "yPct": 56, "scale": 1.15, "color": "#2146C7", "secondaryColor": "#FFFFFF", "movement": "BEAT_BOUNCE", "entrance": "POP", "depthLayer": 3},
            {"id": f"comp-{scene_idx}", "kind": "Computer", "xPct": 86, "yPct": 72, "scale": 0.95, "color": "#FF5A5F", "secondaryColor": "#5BE3B6", "movement": "FLOAT_BOB", "entrance": "SLIDE_LEFT", "depthLayer": 3},
            {"id": f"flw-{scene_idx}", "kind": "Flowers", "xPct": 66, "yPct": 80, "scale": 0.75, "color": "#5BE3B6", "secondaryColor": "#FFD84D", "movement": "FLOAT_BOB", "depthLayer": 2},
        ]

    if layout == "SPLIT_COMPOSITION":
        if is_portrait:
            return [
                {"id": f"station-{scene_idx}", "kind": "TrainStation", "xPct": 50, "yPct": 68, "scale": 0.92, "color": "#FFD84D", "secondaryColor": "#2EC4D6", "movement": "NONE", "entrance": "SLIDE_UP", "depthLayer": 2},
                {"id": f"train-{scene_idx}", "kind": "AnimatedTrain", "xPct": 50, "yPct": 81, "scale": 0.78, "color": "#FFFFFF", "secondaryColor": "#5BE3B6", "movement": "GLIDE_HORIZONTAL", "direction": "RTL", "depthLayer": 3},
                {"id": f"stars-{scene_idx}", "kind": "Stars", "xPct": 16, "yPct": 58, "scale": 0.7, "color": "#FFFFFF", "movement": "BEAT_BOUNCE", "depthLayer": 2},
            ]
        return [
            {"id": f"station-{scene_idx}", "kind": "TrainStation", "xPct": 75, "yPct": 44, "scale": 1.05, "color": "#FFD84D", "secondaryColor": "#2EC4D6", "movement": "NONE", "entrance": "POP", "depthLayer": 2},
            {"id": f"train-{scene_idx}", "kind": "AnimatedTrain", "xPct": 75, "yPct": 72, "scale": 0.85, "color": "#FFFFFF", "secondaryColor": "#5BE3B6", "movement": "FLOAT_BOB", "entrance": "SLIDE_LEFT", "depthLayer": 3},
            {"id": f"zig-{scene_idx}", "kind": "DecorativeShapes", "xPct": 88, "yPct": 20, "scale": 0.75, "color": "#FFFFFF", "variant": "ZIGZAG", "movement": "BEAT_BOUNCE", "depthLayer": 1},
        ]

    if layout == "CHORUS_HIGHLIGHT":
        return [
            {"id": f"burst1-{scene_idx}", "kind": "DecorativeShapes", "xPct": 14, "yPct": 18 if is_portrait else 22, "scale": 0.9 * s, "color": c_accent, "secondaryColor": "#5BE3B6", "variant": "RING_BURST", "movement": "ROTATE_SLOW", "depthLayer": 1},
            {"id": f"burst2-{scene_idx}", "kind": "DecorativeShapes", "xPct": 86, "yPct": 18 if is_portrait else 22, "scale": 0.85 * s, "color": "#FF5A5F", "secondaryColor": c_accent, "variant": "RING_BURST", "movement": "ROTATE_SLOW", "depthLayer": 1},
            {"id": f"train-{scene_idx}", "kind": "AnimatedTrain", "xPct": 50, "yPct": 82 if is_portrait else 80, "scale": 0.98 * s, "color": c_accent, "secondaryColor": "#FF5A5F", "movement": "PARADE_LOOP", "direction": "LTR", "depthLayer": 3},
            {"id": f"stars-{scene_idx}", "kind": "Stars", "xPct": 84, "yPct": 72 if is_portrait else 74, "scale": 0.85 * s, "color": "#FFFFFF", "movement": "BEAT_BOUNCE", "depthLayer": 2},
        ]

    if layout == "MULTI_OBJECT_COLLAGE":
        return [
            {"id": f"phone-{scene_idx}", "kind": "Smartphone", "xPct": 18 if is_portrait else 14, "yPct": 18 if is_portrait else 28, "scale": 0.82 * s, "color": "#2146C7", "secondaryColor": "#FFD84D", "movement": "FLOAT_BOB", "entrance": "POP", "depthLayer": 2},
            {"id": f"comp-{scene_idx}", "kind": "Computer", "xPct": 82 if is_portrait else 86, "yPct": 18 if is_portrait else 28, "scale": 0.78 * s, "color": "#7B5CFF", "secondaryColor": "#FFD84D", "movement": "FLOAT_BOB", "entrance": "POP", "depthLayer": 2},
            {"id": f"veh-{scene_idx}", "kind": "Vehicles", "xPct": 24 if is_portrait else 18, "yPct": 78 if is_portrait else 78, "scale": 0.85 * s, "color": "#FF5A5F", "secondaryColor": "#FFD84D", "movement": "BEAT_BOUNCE", "entrance": "SLIDE_RIGHT", "depthLayer": 3},
            {"id": f"flw-{scene_idx}", "kind": "Flowers", "xPct": 80 if is_portrait else 84, "yPct": 78 if is_portrait else 78, "scale": 0.88 * s, "color": "#FF8A3D", "secondaryColor": "#FFFFFF", "movement": "ROTATE_SLOW", "depthLayer": 2},
            {"id": f"char-{scene_idx}", "kind": "Characters", "xPct": 50, "yPct": 80 if is_portrait else 82, "scale": 0.78 * s, "color": "#131D3B", "secondaryColor": "#FFD84D", "movement": "BEAT_BOUNCE", "depthLayer": 3},
        ]

    if layout == "REPEATING_MOTIF_PARADE":
        return [
            {"id": f"cl-{scene_idx}", "kind": "Clouds", "xPct": 20, "yPct": 12 if is_portrait else 16, "scale": 0.78 * s, "color": "#FFFFFF", "movement": "FLOAT_BOB", "depthLayer": 1},
            {"id": f"t1-{scene_idx}", "kind": "AnimatedTrain", "xPct": 30, "yPct": 68 if is_portrait else 71, "scale": 0.85 * s, "color": "#FFFFFF", "secondaryColor": "#2146C7", "movement": "PARADE_LOOP", "direction": "LTR", "depthLayer": 3},
            {"id": f"v1-{scene_idx}", "kind": "Vehicles", "xPct": 76, "yPct": 68 if is_portrait else 72, "scale": 0.8 * s, "color": "#FFD84D", "secondaryColor": "#131D3B", "movement": "PARADE_LOOP", "direction": "RTL", "depthLayer": 2},
            {"id": f"track-{scene_idx}", "kind": "RailwayTrack", "xPct": 50, "yPct": 79 if is_portrait else 84, "scale": (1.05 if is_portrait else 1.45), "color": "#131D3B", "secondaryColor": "#FFFFFF", "movement": "NONE", "depthLayer": 2},
        ]

    if layout == "MINIMALIST_LYRIC":
        return [
            {"id": f"moon-{scene_idx}", "kind": "Moon", "xPct": 78 if is_portrait else 84, "yPct": 16 if is_portrait else 22, "scale": 0.9 * s, "color": c_accent, "movement": "FLOAT_BOB", "depthLayer": 1},
            {"id": f"stars-{scene_idx}", "kind": "Stars", "xPct": 20 if is_portrait else 16, "yPct": 18 if is_portrait else 24, "scale": 0.85 * s, "color": "#FFFFFF", "movement": "BEAT_BOUNCE", "depthLayer": 1},
            {"id": f"stars2-{scene_idx}", "kind": "Stars", "xPct": 50, "yPct": 82 if is_portrait else 84, "scale": 0.75 * s, "color": c_accent, "movement": "FLOAT_BOB", "depthLayer": 1},
        ]

    if layout == "FULL_KINETIC_WORDS":
        return [
            {"id": f"dot-{scene_idx}", "kind": "DecorativeShapes", "xPct": 12, "yPct": 14, "scale": 0.72 * s, "color": c_accent, "secondaryColor": "#FFFFFF", "variant": "DOT_GRID", "movement": "BEAT_BOUNCE", "depthLayer": 1},
            {"id": f"zig-{scene_idx}", "kind": "DecorativeShapes", "xPct": 88, "yPct": 84, "scale": 0.78 * s, "color": "#FF5A5F", "variant": "ZIGZAG", "movement": "FLOAT_BOB", "depthLayer": 1},
            {"id": f"flw-{scene_idx}", "kind": "Flowers", "xPct": 14, "yPct": 84, "scale": 0.7 * s, "color": "#FFD84D", "secondaryColor": "#FFFFFF", "movement": "ROTATE_SLOW", "depthLayer": 1},
        ]

    # CENTER_HERO_OBJECT
    return [
        {"id": f"hero-{scene_idx}", "kind": motif_asset, "xPct": 50, "yPct": 58 if is_portrait else 62, "scale": 1.18 * s, "color": c_accent, "secondaryColor": "#5BE3B6", "movement": "BEAT_BOUNCE", "entrance": "POP", "depthLayer": 3},
        {"id": f"city-{scene_idx}", "kind": "CityBuildings", "xPct": 50, "yPct": 78 if is_portrait else 82, "scale": (1.0 if is_portrait else 1.3), "color": "#2146C7", "secondaryColor": c_accent, "movement": "NONE", "depthLayer": 1},
        {"id": f"stars-{scene_idx}", "kind": "Stars", "xPct": 18, "yPct": 44, "scale": 0.78 * s, "color": c_accent, "movement": "FLOAT_BOB", "depthLayer": 2},
        {"id": f"moon-{scene_idx}", "kind": "Moon", "xPct": 84, "yPct": 42, "scale": 0.74 * s, "color": "#FFFFFF", "movement": "FLOAT_BOB", "depthLayer": 2},
    ]


def _extract_sections_for_generation(
    db: Session,
    project: Project,
    payload: FlatVectorGenerateRequest,
) -> tuple[list[dict[str, Any]], float, list[float], str, list[dict[str, Any]]]:
    """
    Gather lyric sections + BPM + beat markers + explicit timing provenance from:
      1) payload.custom_sections (if explicitly sent)
      2) project's SongProject (Music Studio lyrics + Librosa DSP beat markers!)
      3) Original default 9-section 72s template tailored to project topic
    """
    song = db.query(SongProject).filter(SongProject.project_id == project.id).first()
    timeline = (song.timeline_json or {}) if song else {}
    bpm = float(payload.bpm or (song.tempo_bpm if song and song.tempo_bpm else 120.0))
    beat_markers: list[float] = [float(b) for b in (timeline.get("beat_markers_sec") or [])]
    timing_source = str(timeline.get("timing_source") or "AUDIO_ANALYSIS_DRAFT")
    existing_cues: list[dict[str, Any]] = list(timeline.get("lyrics_cues") or [])

    # Check if StyleBlueprint preset overrides palette/typography/transitions
    preset_colors: list[str] = list(payload.palette_cycle or [])
    preset_typos: list[str] = []
    preset_layouts: list[str] = []
    preset_transitions: list[str] = []
    if payload.style_blueprint_id:
        bp = db.query(StyleBlueprint).filter(StyleBlueprint.id == payload.style_blueprint_id).first()
        if bp and isinstance(bp.blueprint_json, dict):
            if not preset_colors and bp.blueprint_json.get("color_presets"):
                preset_colors = list(bp.blueprint_json["color_presets"])
            preset_typos = list(bp.blueprint_json.get("typography_presets") or [])
            preset_layouts = list(bp.blueprint_json.get("scene_templates") or [])
            preset_transitions = list(bp.blueprint_json.get("transition_presets") or [])

    if payload.custom_sections:
        sections: list[dict[str, Any]] = []
        for idx, cs in enumerate(payload.custom_sections):
            default_item = DEFAULT_SECTION_ORDER[idx % len(DEFAULT_SECTION_ORDER)]
            sections.append(
                {
                    "section_type": cs.section_type,
                    "label": cs.label or default_item["label"],
                    "lines": cs.lines or default_item["lines"],
                    "duration_sec": cs.duration_sec,
                    "color_key": cs.color_key or (preset_colors[idx % len(preset_colors)] if preset_colors else default_item["color_key"]),
                    "layout": cs.layout or (preset_layouts[idx % len(preset_layouts)] if preset_layouts else default_item["layout"]),
                    "typography_style": cs.typography_style or (preset_typos[idx % len(preset_typos)] if preset_typos else default_item["typography_style"]),
                    "transition": cs.transition or (preset_transitions[idx % len(preset_transitions)] if preset_transitions else default_item["transition"]),
                    "highlight_words": cs.highlight_words or default_item["highlight_words"],
                }
            )
        return sections, bpm, beat_markers, timing_source, existing_cues

    if song and song.lyrics_sections_json:
        sections = []
        for idx, raw_sec in enumerate(song.lyrics_sections_json):
            default_item = DEFAULT_SECTION_ORDER[idx % len(DEFAULT_SECTION_ORDER)]
            sec_label = str(raw_sec.get("section") or raw_sec.get("label") or default_item["label"])
            sec_upper = sec_label.upper()
            if "CHORUS" in sec_upper or "ĐIỆP KHÚC" in sec_upper:
                sec_type = "PRE_CHORUS" if ("PRE" in sec_upper or "TIỀN" in sec_upper) else "CHORUS"
            elif "INTRO" in sec_upper or "MỞ" in sec_upper:
                sec_type = "INTRO"
            elif "BRIDGE" in sec_upper or "CHUYỂN" in sec_upper:
                sec_type = "BRIDGE"
            elif "OUTRO" in sec_upper or "KẾT" in sec_upper:
                sec_type = "OUTRO"
            else:
                sec_type = "VERSE"

            raw_lines = raw_sec.get("lines") or []
            if isinstance(raw_lines, str):
                raw_lines = [ln.strip() for ln in raw_lines.splitlines() if ln.strip()]
            clean_lines = [str(ln.get("text") if isinstance(ln, dict) else ln).strip() for ln in raw_lines if str(ln.get("text") if isinstance(ln, dict) else ln).strip()]
            if not clean_lines:
                clean_lines = default_item["lines"]

            dur = float(raw_sec.get("duration_sec") or max(6.0, min(12.0, len(clean_lines) * 4.0)))
            sections.append(
                {
                    "section_type": sec_type,
                    "label": sec_label,
                    "lines": clean_lines,
                    "duration_sec": dur,
                    "color_key": preset_colors[idx % len(preset_colors)] if preset_colors else default_item["color_key"],
                    "layout": preset_layouts[idx % len(preset_layouts)] if preset_layouts else default_item["layout"],
                    "typography_style": preset_typos[idx % len(preset_typos)] if preset_typos else default_item["typography_style"],
                    "transition": preset_transitions[idx % len(preset_transitions)] if preset_transitions else default_item["transition"],
                    "highlight_words": default_item["highlight_words"],
                }
            )
        return sections, bpm, beat_markers, timing_source, existing_cues

    # Default original 9-section 72s composition
    sections = []
    for idx, item in enumerate(DEFAULT_SECTION_ORDER):
        sec = dict(item)
        if preset_colors:
            sec["color_key"] = preset_colors[idx % len(preset_colors)]
        if preset_typos:
            sec["typography_style"] = preset_typos[idx % len(preset_typos)]
        if preset_layouts:
            sec["layout"] = preset_layouts[idx % len(preset_layouts)]
        if preset_transitions:
            sec["transition"] = preset_transitions[idx % len(preset_transitions)]
        sections.append(sec)
    return sections, bpm, beat_markers, timing_source, existing_cues


def generate_flat_vector_composition(
    db: Session,
    project_id: str,
    payload: FlatVectorGenerateRequest,
) -> RemotionCompositionRecordResponse:
    project = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not project:
        raise LookupError("Không tìm thấy dự án.")

    sections, bpm, beat_markers, timing_source, existing_cues = _extract_sections_for_generation(db, project, payload)

    # Resolve available audio tracks (preserve original song/instrumental/voiceover/SFX!)
    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    song_track = next((t for t in tracks if t.track_type == "SONG" and t.asset_id), None)
    music_track = next((t for t in tracks if t.track_type in ("MUSIC", "AMBIENCE") and t.asset_id), None)
    voice_track = next((t for t in tracks if t.track_type == "VOICEOVER" and t.asset_id), None)
    sfx_track = next((t for t in tracks if t.track_type == "SFX" and t.asset_id), None)

    width, height = (1920, 1080) if payload.aspect_ratio == "16:9" else (1080, 1920)
    fps = payload.fps

    # Build beat markers cleanly from BPM ONLY if no real Librosa markers exist yet
    total_sec = sum(float(s["duration_sec"]) for s in sections)
    if not beat_markers:
        beat_step = 60.0 / max(50.0, bpm)
        cur = 0.0
        while cur < total_sec:
            beat_markers.append(round(cur, 3))
            cur += beat_step
        if timing_source == "PROVIDER_SYNCED":
            timing_source = "AUDIO_ANALYSIS_DRAFT"

    # Build FLAT_VECTOR_MV scenes & synchronized lyric cues
    scenes: list[MotionSceneSpec] = []
    lyrics_cues: list[dict[str, Any]] = []
    cursor_sec = 0.0

    for idx, sec in enumerate(sections):
        dur = float(sec["duration_sec"])
        lines: list[str] = list(sec["lines"])
        line_step = dur / max(1, len(lines))
        scene_lyric_items: list[dict[str, Any]] = []

        for l_idx, line_text in enumerate(lines):
            l_start = round(cursor_sec + l_idx * line_step, 3)
            l_end = round(cursor_sec + (l_idx + 1) * line_step, 3)
            scene_lyric_items.append(
                {
                    "text": line_text,
                    "start_sec": l_start,
                    "end_sec": l_end,
                    "highlight_words": sec.get("highlight_words") or [],
                }
            )
            lyrics_cues.append(
                {
                    "line_id": f"fv-{idx + 1}-{l_idx + 1}",
                    "section_label": sec["label"],
                    "text": line_text,
                    "start_sec": l_start,
                    "end_sec": l_end,
                }
            )

        color_key = sec["color_key"]
        split_color_key = FLAT_COLOR_CATALOG[(idx + 3) % len(FLAT_COLOR_CATALOG)]["key"]
        if split_color_key == color_key:
            split_color_key = "YELLOW" if color_key != "YELLOW" else "ROYAL_BLUE"

        objects = _build_adaptive_objects_for_layout(
            layout=sec["layout"],
            color_key=color_key,
            aspect_ratio=payload.aspect_ratio,
            motif_asset=payload.motif_asset or "AnimatedTrain",
            scene_idx=idx,
        )

        energy = "HIGH" if sec["section_type"] == "CHORUS" else ("CALM" if sec["section_type"] == "BRIDGE" else "MEDIUM")
        text_area_pct = 58 if sec["layout"] in ("FULL_KINETIC_WORDS", "CHORUS_HIGHLIGHT") else (48 if sec["layout"] == "LARGE_TYPO_SMALL_ILLUS" else 42)

        scenes.append(
            MotionSceneSpec(
                scene_id=f"fv-scene-{idx + 1:02d}",
                scene_code=f"MV-{idx + 1:02d}",
                title=sec["label"],
                duration_sec=dur,
                narration_text=" ".join(lines),
                renderer="FLAT_VECTOR_MV",
                transition_in="FADE",
                backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="DAY", parallax_speed=0.0, particles="NONE"),
                media_layer=MotionMediaLayerSpec(media_type="NONE"),
                actors=[],
                flat_vector_scene={
                    "musicSection": sec["section_type"],
                    "colorKey": color_key,
                    "splitColorKey": split_color_key,
                    "layout": sec["layout"],
                    "transition": sec["transition"],
                    "typographyStyle": sec["typography_style"],
                    "textAreaPct": text_area_pct,
                    "sectionBadge": sec["label"],
                    "primaryText": lines[0] if lines else sec["label"],
                    "highlightWords": sec.get("highlight_words") or [],
                    "lyricLines": scene_lyric_items,
                    "energyLevel": energy,
                    "objects": objects,
                },
                typography=MotionTypographySpec(
                    kicker=sec["label"],
                    headline=lines[0] if lines else sec["label"],
                    animation="WORD_POP",
                    position="CENTER",
                    highlight_words=sec.get("highlight_words") or [],
                ),
                hud=MotionHudSpec(time_badge=sec["section_type"], show_scene_code=False, show_progress_bar=False),
            )
        )
        cursor_sec += dur

    comp = MotionCompositionPayload(
        title=payload.topic or project.title,
        production_mode="FLAT_VECTOR_MUSIC_VIDEO",
        audio_mode="MUSIC_VIDEO",
        width=width,
        height=height,
        fps=fps,
        show_debug_hud=False,
        theme=MotionThemeSpec(
            palette_id="flat-vector-mv",
            bg_primary="#131D3B",
            bg_secondary="#2146C7",
            accent_primary="#FFD84D",
            accent_secondary="#2EC4D6",
            text_primary="#FFFFFF",
            text_muted="#CBD5E1",
        ),
        audio=MotionAudioSpec(
            song_url=_asset_url(song_track.asset_id) if song_track else None,
            song_volume=1.0,
            voiceover_url=_asset_url(voice_track.asset_id) if voice_track else None,
            voiceover_volume=0.95,
            music_url=_asset_url(music_track.asset_id) if (music_track and not song_track) else None,
            music_volume=0.88 if not voice_track else 0.32,
            sfx_url=_asset_url(sfx_track.asset_id) if sfx_track else None,
            sfx_volume=0.55,
            duck_music_during_voice=bool(voice_track),
            fade_out_sec=1.5,
        ),
        subtitles=MotionSubtitleSpec(enabled=False, style="KARAOKE_PILL", cues=[]),
        caption_overlay=None,
        music_sync=MotionMusicSyncSpec(
            enabled=True,
            bpm=bpm,
            beat_markers_sec=beat_markers,
            visualizer_style="SPECTRUM_BARS",
            lyrics_style="KARAOKE_SWEEP",
            timing_source=timing_source,
            lyrics_cues=existing_cues if existing_cues else lyrics_cues,
        ),
        scenes=scenes,
    )

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project.id).first()
    if rec is None:
        rec = MotionComposition(
            project_id=project.id,
            production_mode="FLAT_VECTOR_MUSIC_VIDEO",
            aspect_ratio=payload.aspect_ratio,
            width=width,
            height=height,
            fps=fps,
            composition_json=comp.model_dump(),
            approval_status="DRAFT",
            version_no=1,
        )
        db.add(rec)
    else:
        rec.production_mode = "FLAT_VECTOR_MUSIC_VIDEO"
        rec.aspect_ratio = payload.aspect_ratio
        rec.width = width
        rec.height = height
        rec.fps = fps
        rec.composition_json = comp.model_dump()
        rec.approval_status = "DRAFT"
        rec.version_no += 1

    db.commit()
    db.refresh(rec)
    return remotion_service._serialize_record(rec)


def adapt_flat_vector_composition_aspect(
    comp: MotionCompositionPayload,
    target_aspect: str,
    target_width: int,
    target_height: int,
    target_fps: int,
) -> MotionCompositionPayload:
    """
    Adapt an existing FLAT_VECTOR_MUSIC_VIDEO composition to a new aspect ratio
    (16:9 <-> 9:16) by recalculating flat-vector object placement & scale — NEVER cropping!
    """
    adapted_scenes: list[MotionSceneSpec] = []
    for idx, sc in enumerate(comp.scenes):
        if sc.renderer == "FLAT_VECTOR_MV" and isinstance(sc.flat_vector_scene, dict):
            fv = dict(sc.flat_vector_scene)
            layout = str(fv.get("layout") or "LARGE_TYPO_SMALL_ILLUS")
            color_key = str(fv.get("colorKey") or "ROYAL_BLUE")
            # Preserve motif kind if AnimatedTrain or custom
            existing_objs = fv.get("objects") or []
            motif_kind = next(
                (o.get("kind") for o in existing_objs if o.get("kind") in ("AnimatedTrain", "Vehicles", "Characters")),
                "AnimatedTrain",
            )
            fv["objects"] = _build_adaptive_objects_for_layout(
                layout=layout,
                color_key=color_key,
                aspect_ratio=target_aspect,
                motif_asset=str(motif_kind),
                scene_idx=idx,
            )
            adapted_scenes.append(sc.model_copy(update={"flat_vector_scene": fv}))
        else:
            adapted_scenes.append(sc)

    return comp.model_copy(
        update={
            "width": target_width,
            "height": target_height,
            "fps": target_fps,
            "scenes": adapted_scenes,
        }
    )


def save_flat_vector_style_preset(
    db: Session,
    project_id: str,
    payload: FlatVectorStylePresetSaveRequest,
) -> dict[str, Any]:
    project = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not project:
        raise LookupError("Không tìm thấy dự án.")

    colors = payload.color_presets or ["NAVY", "YELLOW", "CORAL_RED", "ROYAL_BLUE", "MINT_GREEN", "ORANGE", "PURPLE", "CYAN"]
    typos = payload.typography_presets or ["WordReveal", "SlideIn", "PopAnimation", "WordByWordHighlight", "TextHighlight", "KaraokeText"]
    assets = payload.asset_collection or ["AnimatedTrain", "CityBuildings", "RailwayTrack", "Characters", "Computer", "Smartphone", "Stars", "Moon", "Flowers"]
    animations = payload.animation_presets or ["GLIDE_HORIZONTAL", "BEAT_BOUNCE", "FLOAT_BOB", "PARADE_LOOP", "ROTATE_SLOW"]
    templates = payload.scene_templates or [item["key"] for item in FLAT_LAYOUT_CATALOG]
    transitions = payload.transition_presets or [item["key"] for item in FLAT_TRANSITION_CATALOG]
    music_sync = payload.music_sync_settings or {"default_bpm": 120, "beat_reactive_scale": True, "section_color_switch": True}

    bp_json = {
        "engine": "FLAT_VECTOR_MUSIC_VIDEO",
        "source_project_id": project.id,
        "description": payload.description,
        "color_presets": colors,
        "typography_presets": typos,
        "asset_collection": assets,
        "animation_presets": animations,
        "scene_templates": templates,
        "transition_presets": transitions,
        "music_sync_settings": music_sync,
    }

    md = "\n".join(
        [
            f"# STYLE BLUEPRINT (FLAT VECTOR MV) — {payload.title}",
            "",
            payload.description or "Bộ phong cách MV hoạt hình phẳng 2D kết hợp chữ động tiếng Việt (nguyên bản, tái sử dụng đa dự án).",
            "",
            f"- **Bảng màu khối phẳng**: {', '.join(colors)}",
            f"- **Hiệu ứng chữ động**: {', '.join(typos)}",
            f"- **Bộ hình minh họa SVG**: {', '.join(assets)}",
            f"- **Chuyển động đồ họa**: {', '.join(animations)}",
            f"- **Bố cục phân cảnh**: {', '.join(templates)}",
            f"- **Chuyển cảnh đồ họa**: {', '.join(transitions)}",
            f"- **Đồng bộ âm nhạc**: `{json.dumps(music_sync, ensure_ascii=False)}`",
        ]
    )

    bp = StyleBlueprint(
        title=payload.title,
        version_no=1,
        approval_status="APPROVED" if payload.approve_immediately else "DRAFT",
        blueprint_json=bp_json,
        markdown_content=md,
        versions_history_json=[],
        source_reference_ids_json=[],
    )
    db.add(bp)
    db.commit()
    db.refresh(bp)

    return {
        "id": bp.id,
        "title": bp.title,
        "version_no": bp.version_no,
        "approval_status": bp.approval_status,
        "blueprint_json": bp.blueprint_json,
        "markdown_content": bp.markdown_content,
        "updated_at": bp.updated_at.isoformat() if bp.updated_at else None,
    }


# Hardware-safe heavy render guard (RTX 3050 Laptop 4GB VRAM / 16GB RAM):
# Maximum 1 heavy render process at a time; REMOTION_CONCURRENCY capped at 1 until proven stable at 2.
_HEAVY_RENDER_LOCK = threading.Lock()
DEFAULT_FLAT_VECTOR_CONCURRENCY = 1
MAX_SAFE_FLAT_VECTOR_CONCURRENCY = 1


def resolve_flat_vector_concurrency(requested: int | str | None = None) -> int:
    """
    Resolve REMOTION_CONCURRENCY safely for RTX 3050 Laptop (4GB VRAM / 16GB RAM).
    - Default is 1.
    - Invalid, non-numeric, <= 0, or oversized values safely fall back/clamp to 1.
    - Capped at MAX_SAFE_FLAT_VECTOR_CONCURRENCY (1) until stability at 2 is empirically proven.
    """
    raw = requested if requested is not None else os.environ.get("REMOTION_CONCURRENCY")
    if raw is None:
        return DEFAULT_FLAT_VECTOR_CONCURRENCY
    try:
        parsed = int(str(raw).strip())
    except (TypeError, ValueError):
        return DEFAULT_FLAT_VECTOR_CONCURRENCY
    if parsed < 1:
        return DEFAULT_FLAT_VECTOR_CONCURRENCY
    return min(parsed, MAX_SAFE_FLAT_VECTOR_CONCURRENCY)


def _render_single_flat_vector_variant(
    db: Session,
    project: Project,
    comp: MotionCompositionPayload,
    aspect_ratio: str,
    title: str,
    preset_key: str,
    concurrency: int | None = None,
) -> tuple[dict[str, Any], Path, RenderOutput]:
    runtime = remotion_service.get_remotion_runtime_status()
    if not runtime.ready_to_render:
        raise RuntimeError("Môi trường Remotion chưa sẵn sàng trên máy.")

    effective_concurrency = resolve_flat_vector_concurrency(concurrency)
    env, ff_info = build_ffmpeg_subprocess_env(os.environ)
    env["REMOTION_CONCURRENCY"] = str(effective_concurrency)

    if not _HEAVY_RENDER_LOCK.acquire(blocking=False):
        raise RuntimeError(
            "Đang có một tiến trình render nặng khác đang chạy. "
            "Hệ thống giới hạn tuần tự tối đa 1 render nặng tại một thời điểm để bảo vệ RAM/VRAM."
        )

    project_dir = ensure_project_storage(project.id)
    render_dir = project_dir / "renders"
    render_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = render_dir / f"_fv_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    safe_tag = preset_key.lower().replace(":", "x")
    out_filename = f"flat_vector_mv_{safe_tag}_{uuid.uuid4().hex[:8]}.mp4"
    out_path = render_dir / out_filename
    succeeded = False

    try:
        props_path = tmp_dir / "props.json"
        media_map_path = tmp_dir / "media_map.json"
        media_map = remotion_service._build_local_media_map(db, comp)
        props_path.write_text(json.dumps(comp.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        media_map_path.write_text(json.dumps(media_map, ensure_ascii=False, indent=2), encoding="utf-8")

        job = GenerationJob(
            project_id=project.id,
            job_type="REMOTION_RENDER",
            provider="remotion_local",
            model=f"remotion-flat-vector-{runtime.remotion_version or '4.x'}",
            status=JobStatus.RUNNING.value,
            input_json={
                "preset": preset_key,
                "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
                "aspect_ratio": aspect_ratio,
                "width": comp.width,
                "height": comp.height,
                "fps": comp.fps,
                "scenes_count": len(comp.scenes),
                "concurrency": effective_concurrency,
                "ffmpeg_source": ff_info.get("source"),
                "cost_tier": "FREE_LOCAL",
            },
        )
        db.add(job)
        db.flush()
        db.add(
            JobEvent(
                job_id=job.id,
                event_type="INFO",
                message=(
                    f"Bắt đầu render Flat Vector MV {comp.width}×{comp.height} @ {comp.fps}fps "
                    f"({aspect_ratio}, concurrency={effective_concurrency})..."
                ),
            )
        )
        db.commit()

        node_bin = remotion_service._detect_node_executable() or "node"

        try:
            cmd = [
                node_bin,
                str(remotion_service.REMOTION_RENDER_SCRIPT),
                "--props",
                str(props_path),
                "--output",
                str(out_path),
                "--media-map",
                str(media_map_path),
            ]
            proc = subprocess.run(
                cmd,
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
                raise RuntimeError(f"Render Flat Vector MV thất bại (exit {proc.returncode}): {combined_log[-1400:]}")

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
                        metadata_json={"project_id": project.id, "kind": "flat_vector_mv_thumbnail"},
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
                    "render_engine": "REMOTION",
                    "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
                    "aspect_ratio": aspect_ratio,
                    "fps": comp.fps,
                },
            )
            db.add(asset)
            db.flush()

            render_row = RenderOutput(
                project_id=project.id,
                job_id=job.id,
                title=title,
                preset=preset_key,
                aspect_ratio=aspect_ratio,
                target_width=probe.width or comp.width,
                target_height=probe.height or comp.height,
                fps=float(probe.fps or comp.fps),
                source_max_resolution=f"{comp.width}×{comp.height} (Flat Vector SVG/Remotion)",
                upscaled=False,
                burn_subtitles=False,
                audio_ducking=bool(comp.audio.duck_music_during_voice),
                transition_type="FLAT_GRAPHIC",
                asset_id=asset.id,
                thumbnail_asset_id=thumb_asset_id,
                duration_ms=probe.duration_ms,
                size_bytes=size_bytes,
                video_codec=probe.video_codec or "h264",
                audio_codec=probe.audio_codec,
                has_audio=probe.has_audio,
                render_engine="REMOTION",
                production_mode="FLAT_VECTOR_MUSIC_VIDEO",
                caption_variant="STANDARD",
                ffmpeg_log=combined_log[-8000:],
                status="SUCCEEDED",
                timeline_snapshot_json={
                    "render_engine": "REMOTION",
                    "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
                    "aspect_ratio": aspect_ratio,
                    "scenes_count": len(comp.scenes),
                    "has_song": bool(comp.audio.song_url),
                    "has_music": bool(comp.audio.music_url),
                    "bpm": comp.music_sync.bpm,
                    "timing_source": comp.music_sync.timing_source,
                    "concurrency": effective_concurrency,
                },
            )
            db.add(render_row)

            job.status = JobStatus.SUCCEEDED.value
            job.progress = 100
            job.completed_at = _utcnow()
            job.output_json = {"render_id": render_row.id, "asset_id": asset.id, "size_bytes": size_bytes}
            project.status = ProjectStatus.COMPLETED.value
            db.commit()
            db.refresh(render_row)

            succeeded = True
            serialized = _serialize_render(render_row, project).model_dump()
            serialized["local_file_path"] = str(out_path.resolve())
            return serialized, out_path, render_row
        except Exception as exc:
            job.status = JobStatus.FAILED.value
            job.error_message = str(exc)[:1000]
            job.completed_at = _utcnow()
            db.commit()
            raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not succeeded and out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        _HEAVY_RENDER_LOCK.release()


def validate_flat_vector_final_render_gate(
    db: Session,
    project_id: str,
    rec: MotionComposition | None,
    *,
    requested_outputs: list[str],
    fps: int = 30,
) -> tuple[MotionCompositionPayload, dict[str, MotionCompositionPayload]]:
    """
    Non-bypassable Final Render Gate & dual-aspect preflight for FLAT_VECTOR_MUSIC_VIDEO.
    Validates composition existence, Scene Review Gate (APPROVED + matching SHA-256 fingerprint),
    CaptionTrack approval (when captions are enabled), and BOTH target aspect ratios BEFORE any render starts.
    """
    composition_errors: list[str] = []
    caption_errors: list[str] = []

    if rec is None or rec.production_mode != "FLAT_VECTOR_MUSIC_VIDEO":
        composition_errors.append(
            "Chưa có MotionComposition ở chế độ FLAT_VECTOR_MUSIC_VIDEO. "
            "Không tự động tạo mới composition cho bản render cuối; hãy tạo và duyệt từng cảnh trước."
        )
        raise scene_review_service.FinalRenderGateError(
            {
                "code": "FINAL_RENDER_GATE_BLOCKED",
                "message": composition_errors[0],
                "requested_outputs": requested_outputs,
                "composition_errors": composition_errors,
                "unapproved_scenes": [],
                "missing_fingerprint_scenes": [],
                "mismatched_fingerprint_scenes": [],
                "caption_errors": caption_errors,
            }
        )

    base_comp = MotionCompositionPayload.model_validate(rec.composition_json)

    # 1. Scene Review Gate (non-bypassable: non-empty, all APPROVED, fingerprint exists & matches)
    gate_report = scene_review_service.evaluate_scene_review_gate_detailed(base_comp)
    composition_errors.extend(gate_report["composition_errors"])

    # 2. Verify every scene is valid FLAT_VECTOR_MV
    for idx, sc in enumerate(base_comp.scenes, start=1):
        code = sc.scene_code or f"MV-{idx:02d}"
        if sc.renderer != "FLAT_VECTOR_MV" or not isinstance(sc.flat_vector_scene, dict):
            composition_errors.append(
                f"Cảnh {code} không hợp lệ cho FLAT_VECTOR_MUSIC_VIDEO (renderer={sc.renderer})."
            )

    # 3. CaptionTrack Gate (Method A: mandatory APPROVED if final render uses captions / CaptionTrack)
    uses_captions = bool(
        (isinstance(base_comp.caption_overlay, dict) and base_comp.caption_overlay.get("enabled"))
        or base_comp.subtitles.enabled
    )
    if uses_captions:
        caption_track = (
            db.query(CaptionTrack)
            .filter(CaptionTrack.project_id == project_id)
            .order_by(CaptionTrack.updated_at.desc())
            .first()
        )
        if not caption_track:
            caption_errors.append(
                "Final render bật phụ đề nhưng chưa có CaptionTrack đã duyệt (proofread_status=APPROVED)."
            )
        elif caption_track.proofread_status != "APPROVED":
            caption_errors.append(
                f"CaptionTrack ({caption_track.id}) đang ở trạng thái {caption_track.proofread_status}, "
                "bắt buộc proofread_status=APPROVED trước khi render bản cuối."
            )

    # 4. Preflight ALL requested final outputs BEFORE starting the first render
    adapted_outputs: dict[str, MotionCompositionPayload] = {}
    if not composition_errors:
        for out_key in requested_outputs:
            if out_key == "16:9":
                adapted = adapt_flat_vector_composition_aspect(base_comp, "16:9", 1920, 1080, fps)
                if adapted.width != 1920 or adapted.height != 1080 or not adapted.scenes:
                    composition_errors.append("Preflight bản ngang 16:9 (1920×1080) thất bại.")
                else:
                    adapted_outputs["16:9"] = adapted
            elif out_key == "9:16":
                adapted = adapt_flat_vector_composition_aspect(base_comp, "9:16", 1080, 1920, fps)
                if adapted.width != 1080 or adapted.height != 1920 or not adapted.scenes:
                    composition_errors.append("Preflight bản dọc 9:16 (1080×1920) thất bại.")
                else:
                    adapted_outputs["9:16"] = adapted
            else:
                composition_errors.append(f"Tỷ lệ xuất bản cuối không được hỗ trợ: {out_key}.")

    has_failure = bool(
        composition_errors
        or caption_errors
        or not gate_report["passed"]
    )
    if has_failure:
        reasons: list[str] = []
        if composition_errors:
            reasons.extend(composition_errors)
        if gate_report["unapproved_scenes"]:
            codes = ", ".join(s["scene_code"] for s in gate_report["unapproved_scenes"])
            reasons.append(f"Cảnh chưa APPROVED: {codes}.")
        if gate_report["missing_fingerprint_scenes"]:
            codes = ", ".join(s["scene_code"] for s in gate_report["missing_fingerprint_scenes"])
            reasons.append(f"Cảnh thiếu approvedFingerprint: {codes}.")
        if gate_report["mismatched_fingerprint_scenes"]:
            codes = ", ".join(s["scene_code"] for s in gate_report["mismatched_fingerprint_scenes"])
            reasons.append(f"Cảnh có approvedFingerprint không khớp nội dung hiện tại: {codes}.")
        if caption_errors:
            reasons.extend(caption_errors)

        raise scene_review_service.FinalRenderGateError(
            {
                "code": "FINAL_RENDER_GATE_BLOCKED",
                "message": " | ".join(reasons),
                "requested_outputs": requested_outputs,
                "composition_errors": composition_errors,
                "unapproved_scenes": gate_report["unapproved_scenes"],
                "missing_fingerprint_scenes": gate_report["missing_fingerprint_scenes"],
                "mismatched_fingerprint_scenes": gate_report["mismatched_fingerprint_scenes"],
                "caption_errors": caption_errors,
            }
        )

    return base_comp, adapted_outputs


def render_flat_vector_dual_aspect(
    db: Session,
    project_id: str,
    payload: FlatVectorDualAspectRenderRequest,
) -> FlatVectorDualAspectRenderResponse:
    """
    Sequential Dual-Aspect Render with non-bypassable Final Render Gate:
      - PREVIEW_540P (render_preview_first only): allowed before scene approval.
      - FINAL outputs (1920×1080 and/or 1080×1920): strictly require existing FLAT_VECTOR_MUSIC_VIDEO
        composition, all scenes APPROVED with valid SHA-256 approvedFingerprint, CaptionTrack APPROVED
        (if captions enabled), and full preflight of ALL requested outputs BEFORE any render starts.
    """
    project = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not project:
        raise LookupError("Không tìm thấy dự án.")

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project.id).first()
    requested_finals: list[str] = []
    if payload.render_horizontal_16_9:
        requested_finals.append("16:9")
    if payload.render_vertical_9_16:
        requested_finals.append("9:16")

    adapted_finals: dict[str, MotionCompositionPayload] = {}
    if requested_finals:
        # Non-bypassable Gate + full dual-aspect preflight BEFORE starting ANY render (even preview!)
        base_comp, adapted_finals = validate_flat_vector_final_render_gate(
            db,
            project.id,
            rec,
            requested_outputs=requested_finals,
            fps=payload.fps,
        )
    else:
        # Preview-only path (PREVIEW_540P): allowed before approval
        if not rec or rec.production_mode != "FLAT_VECTOR_MUSIC_VIDEO":
            generate_flat_vector_composition(
                db,
                project.id,
                FlatVectorGenerateRequest(
                    aspect_ratio="16:9",
                    fps=30,
                    style_blueprint_id=payload.style_blueprint_id,
                ),
            )
            rec = db.query(MotionComposition).filter(MotionComposition.project_id == project.id).first()
        assert rec is not None
        base_comp = MotionCompositionPayload.model_validate(rec.composition_json)

    base_title = payload.title or project.title

    preview_res: dict[str, Any] | None = None
    horiz_res: dict[str, Any] | None = None
    vert_res: dict[str, Any] | None = None
    qa_horiz = None
    qa_vert = None

    # 1) Optional low-res preview first
    if payload.render_preview_first:
        prev_comp = adapt_flat_vector_composition_aspect(base_comp, "16:9", 960, 540, 15)
        preview_res, _, _ = _render_single_flat_vector_variant(
            db,
            project,
            prev_comp,
            aspect_ratio="16:9",
            title=f"{base_title} (Preview Nhanh 540p · 15fps)",
            preset_key="FV_PREVIEW_16x9_540P",
        )

    # 2) Horizontal 1920x1080 (sequential, preflight-validated)
    if payload.render_horizontal_16_9:
        h_comp = adapted_finals["16:9"]
        horiz_res, _, h_row = _render_single_flat_vector_variant(
            db,
            project,
            h_comp,
            aspect_ratio="16:9",
            title=f"{base_title} (MV Ngang 1920×1080 · {payload.fps}fps)",
            preset_key=f"FV_MV_16x9_1080P_{payload.fps}FPS",
        )
        qa_horiz = caption_engine_service.run_render_qa_checks(
            db, project, h_comp, None, rendered_clean=h_row
        )

    # 3) Vertical 1080x1920 (sequential — adaptive layout, NEVER cropped, preflight-validated)
    if payload.render_vertical_9_16:
        v_comp = adapted_finals["9:16"]
        vert_res, _, v_row = _render_single_flat_vector_variant(
            db,
            project,
            v_comp,
            aspect_ratio="9:16",
            title=f"{base_title} (MV Dọc 1080×1920 · {payload.fps}fps)",
            preset_key=f"FV_MV_9x16_1080P_{payload.fps}FPS",
        )
        qa_vert = caption_engine_service.run_render_qa_checks(
            db, project, v_comp, None, rendered_clean=v_row
        )

    # Write combined dual-aspect report
    proj_dir = ensure_project_storage(project.id)
    report_path = proj_dir / "renders" / f"flat_vector_mv_report_{uuid.uuid4().hex[:8]}.md"
    lines = [
        f"# Báo cáo Render MV Hoạt Hình Phẳng (M10.3) — {base_title}",
        "",
        f"- **Chế độ sản xuất**: `FLAT_VECTOR_MUSIC_VIDEO` (Pure SVG + Remotion, 0 USD API)",
        f"- **Số phân cảnh**: {len(base_comp.scenes)} cảnh · BPM: `{base_comp.music_sync.bpm}` · Provenance: `{base_comp.music_sync.timing_source}`",
    ]
    if horiz_res:
        lines.append(f"- **Bản ngang 16:9 (1920×1080)**: `{horiz_res.get('local_file_path')}` ({round((horiz_res.get('size_bytes') or 0) / 1024 / 1024, 2)} MB)")
    if vert_res:
        lines.append(f"- **Bản dọc 9:16 (1080×1920)**: `{vert_res.get('local_file_path')}` ({round((vert_res.get('size_bytes') or 0) / 1024 / 1024, 2)} MB)")
    if qa_horiz:
        lines.append(f"- **QA bản ngang**: `{qa_horiz.overall_status}`")
    if qa_vert:
        lines.append(f"- **QA bản dọc**: `{qa_vert.overall_status}`")
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return FlatVectorDualAspectRenderResponse(
        project_id=project.id,
        production_mode="FLAT_VECTOR_MUSIC_VIDEO",
        preview_render=preview_res,
        horizontal_16_9=horiz_res,
        vertical_9_16=vert_res,
        qa_horizontal=qa_horiz,
        qa_vertical=qa_vert,
        report_markdown_path=str(report_path.resolve()),
    )
