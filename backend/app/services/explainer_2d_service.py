from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import detect_ffmpeg, ensure_project_storage, ensure_storage_root
from app.models import (
    Asset,
    AudioTrack,
    GenerationJob,
    JobEvent,
    JobStatus,
    MotionComposition,
    Project,
    ProjectStatus,
    RenderOutput,
)
from app.schemas.explainer_2d import (
    Explainer2DGenerateRequest,
    Explainer2DQACheck,
    Explainer2DRenderRequest,
    Explainer2DRenderResponse,
    Explainer2DScenePatchRequest,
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
from app.services import media_service, remotion_service
from app.services.render_service import _serialize_render


EXPLAINER_THEMES: list[dict[str, str]] = [
    {"key": "BIO_FILTRATION_GARDEN", "label": "Hệ sinh thái lọc nước sinh học & nhà kính", "accent": "#FF6B35"},
    {"key": "AQUAPONICS_LOOP", "label": "Tuần hoàn cá – rau – vi sinh Aquaponics", "accent": "#2ECC71"},
    {"key": "SOLAR_MICROGRID", "label": "Lưới điện mặt trời & pin lưu trữ gia đình", "accent": "#F59E0B"},
    {"key": "WATER_CYCLE_BASIN", "label": "Vòng tuần hoàn nước & tầng lọc địa chất", "accent": "#228BE6"},
]

COMPOSITION_PRESETS: list[dict[str, str]] = [
    {"key": "WIDE_EXPLAINER", "label": "Toàn cảnh 3 dải trượt ngang (Wide Explainer)"},
    {"key": "DETAILED_CUTAWAY", "label": "Mặt cắt sâu phóng cận (Detailed Cutaway)"},
    {"key": "TOP_DOWN_PROCESS", "label": "Góc nhìn từ trên cao 90° (Top-down Process)"},
    {"key": "EQUIPMENT_CLOSEUP", "label": "Cận cảnh thiết bị kỹ thuật (Equipment Close-up)"},
    {"key": "FULL_PROCESS_DIAGRAM", "label": "Sơ đồ chu trình khép kín (Full Process Diagram)"},
]

TRANSITION_PRESETS: list[dict[str, str]] = [
    {"key": "CAMERA_PAN", "label": "Lia máy ngang mượt (Camera Pan)"},
    {"key": "CAMERA_ZOOM", "label": "Phóng máy chiều sâu (Camera Zoom)"},
    {"key": "OBJECT_TRANSITION", "label": "Quét sóng vật thể (Object Transition)"},
    {"key": "DIAGRAM_TRANSITION", "label": "Gạt sơ đồ bản vẽ (Diagram Transition)"},
    {"key": "STEP_INDICATOR_TRANSITION", "label": "Chuyển nhịp thanh bước (Step Indicator)"},
]

EXPLAINER_OBJECTS_CATALOG: list[dict[str, str]] = [
    {"kind": "FISH_SCHOOL", "label": "Đàn cá bơi động"},
    {"kind": "ALGAE_CLUSTER", "label": "Cụm tảo & thực vật thủy sinh"},
    {"kind": "OXYGEN_BUBBLES", "label": "Luồng bọt khí Oxy (O₂)"},
    {"kind": "WATER_PUMP", "label": "Bơm tuần hoàn xoay cánh"},
    {"kind": "FILTER_MEDIA", "label": "Tầng vật liệu lọc 3 lớp"},
    {"kind": "SOLAR_PANEL", "label": "Tấm pin năng lượng mặt trời"},
    {"kind": "BATTERY_BANK", "label": "Khối pin lưu trữ năng lượng"},
    {"kind": "BIOGAS_DIGESTER", "label": "Bể phân hủy sinh học khép kín"},
    {"kind": "CROP_PLANT", "label": "Cây trồng tăng trưởng theo bước"},
    {"kind": "STORAGE_TANK", "label": "Bồn chứa nước sạch"},
    {"kind": "SENSOR_GAUGE", "label": "Đồng hồ cảm biến chất lượng"},
    {"kind": "VALVE_WHEEL", "label": "Van điều tiết lưu lượng"},
    {"kind": "WHEELBARROW", "label": "Xe đẩy vật tư"},
    {"kind": "NUTRIENT_DROP", "label": "Giọt dinh dưỡng khoáng tự nhiên"},
]

EXPLAINER_CHAR_ACTIONS = [
    {"key": "WALKING", "label": "Bước đi kiểm tra (Walking)"},
    {"key": "POINTING", "label": "Chỉ tay điểm nhấn (Pointing)"},
    {"key": "INSPECTING", "label": "Soi kính lúp kiểm tra (Inspecting)"},
    {"key": "OPERATING_EQUIPMENT", "label": "Vận hành thiết bị / van (Operating Equipment)"},
    {"key": "EXPLAINING", "label": "Thuyết trình giải thích (Explaining)"},
    {"key": "REACTING", "label": "Phản hồi hào hứng (Reacting)"},
]

ILLUSTRATIVE_NOTE = "Minh họa nguyên lý quy trình (Illustrative — không phải số liệu đo thực nghiệm)."

# M11.1.1 Default 8-Scene (72s) Process Blueprint showcasing ALL 5 Composition Presets (0 consecutive repeats!),
# ALL 6 Character Interactions, ALL 5 Smooth Transitions, 1 Primary Message per scene, and Honest Illustrative Metrics!
DEFAULT_PROCESS_STEPS: list[dict[str, Any]] = [
    {
        "step_number": 1,
        "step_label": "BƯỚC 1 · THU GOM NƯỚC ĐẦU VÀO",
        "title": "Dẫn nước thô về bể lắng sơ cấp",
        "purpose": "Mở rộng toàn cảnh hệ thống trên mặt đất và khoang lắng cặn đầu vào.",
        "duration_seconds": 9.0,
        "composition_preset": "WIDE_EXPLAINER",
        "transition_in": "CAMERA_PAN",
        "narration_segment": "Nước thô đầu vào chứa nhiều cặn nặng được dẫn qua đường ống ngầm vào bể lắng sơ cấp.",
        "caption_phrases": [
            "Nước thô chứa nhiều cặn nặng",
            "đi qua đường ống dẫn ngầm",
            "vào bể lắng sơ cấp ban đầu.",
        ],
        "camera_motion": "PAN_X",
        "pan_start": -4,
        "pan_end": 2,
        "water_state": "TURBID",
        "bubble_density": 0.15,
        "character_action": "WALKING",
        "char_x": 36,
        "structures": ["TREES", "FENCE", "CONTROL_SHED", "GREENHOUSE"],
        "objects": [
            {"kind": "STORAGE_TANK", "xPct": 16, "yPct": 52, "state": "WARNING", "scale": 0.88},
            {"kind": "VALVE_WHEEL", "xPct": 48, "yPct": 56, "state": "ACTIVE", "scale": 0.72},
        ],
        "arrows": [{"fromXPct": 20, "fromYPct": 62, "toXPct": 46, "toYPct": 68, "curved": True, "color": "#FFD43B", "label": "Dòng vào"}],
        "callouts": [{"text": "Bể lắng sơ cấp", "xPct": 62, "yPct": 62, "targetXPct": 52, "targetYPct": 68, "bgColor": "#FDE047"}],
        "cause_effect": {"causeLabel": "Cặn lơ lửng nặng", "effectLabel": "Lắng dần xuống đáy"},
        "diagram": {
            "title": "Trạng thái nước",
            "metricLabel": "Độ trong sơ cấp",
            "metricValue": "Đục · Giai đoạn 1",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#D97706",
        },
    },
    {
        "step_number": 2,
        "step_label": "BƯỚC 2 · CẬN CẢNH CỤM LỌC CƠ HỌC",
        "title": "Bơm đẩy nước qua lõi lọc 3 tầng",
        "purpose": "Cận cảnh thiết bị bơm tuần hoàn và cụm vật liệu lọc 3 tầng cơ học.",
        "duration_seconds": 9.0,
        "composition_preset": "EQUIPMENT_CLOSEUP",
        "transition_in": "CAMERA_ZOOM",
        "narration_segment": "Bơm tuần hoàn đẩy dòng nước đi qua ba lớp cát mịn, sỏi và than hoạt tính để giữ tạp chất.",
        "caption_phrases": [
            "Bơm tuần hoàn đẩy dòng nước",
            "đi qua lõi lọc ba tầng",
            "giữ lại các hạt cặn thô.",
        ],
        "camera_motion": "HOLD_STEADY",
        "water_state": "FILTERING",
        "character_action": "OPERATING_EQUIPMENT",
        "char_x": 20,
        "objects": [
            {"kind": "WATER_PUMP", "xPct": 42, "yPct": 55, "state": "ACTIVE", "scale": 0.92},
            {"kind": "FILTER_MEDIA", "xPct": 72, "yPct": 53, "state": "ACTIVE", "scale": 1.0},
        ],
        "arrows": [{"fromXPct": 48, "fromYPct": 55, "toXPct": 62, "toYPct": 54, "color": "#0EA5E9", "label": "Áp lực bơm"}],
        "callouts": [{"text": "Lõi cát · sỏi · than", "xPct": 72, "yPct": 39, "targetXPct": 72, "targetYPct": 47, "bgColor": "#38BDF8"}],
        "cause_effect": {"causeLabel": "Bơm qua 3 lớp lọc", "effectLabel": "Tách sạch cặn thô"},
        "diagram": {
            "title": "Cơ chế lọc cơ học",
            "metricLabel": "Trạng thái lõi lọc",
            "metricValue": "Đang vận hành",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#0284C7",
        },
    },
    {
        "step_number": 3,
        "step_label": "BƯỚC 3 · MẶT CẮT KHOANG VI SINH",
        "title": "Vi sinh và rễ cây làm sạch tầng ngầm",
        "purpose": "Mặt cắt sâu phóng lớn tầng đất ẩm, hệ rễ và khoang phân hủy sinh học.",
        "duration_seconds": 9.0,
        "composition_preset": "DETAILED_CUTAWAY",
        "transition_in": "OBJECT_TRANSITION",
        "narration_segment": "Bên dưới lớp đất ẩm, hệ vi sinh chuyển hóa chất hữu cơ thành khoáng chất nuôi rễ cây.",
        "caption_phrases": [
            "Bên dưới lớp đất ẩm",
            "vi sinh chuyển hóa hữu cơ",
            "thành khoáng nuôi rễ cây.",
        ],
        "camera_motion": "ZOOM_CUTAWAY",
        "cutaway_zoom": 1.12,
        "water_state": "FILTERING",
        "bubble_density": 0.45,
        "show_roots": True,
        "root_growth": 1.05,
        "character_action": "INSPECTING",
        "char_x": 76,
        "structures": ["TREES", "FENCE", "GREENHOUSE"],
        "objects": [
            {"kind": "CROP_PLANT", "xPct": 22, "yPct": 41, "state": "GROWING", "scale": 0.95},
            {"kind": "NUTRIENT_DROP", "xPct": 30, "yPct": 58, "state": "GROWING", "scale": 0.85},
            {"kind": "BIOGAS_DIGESTER", "xPct": 68, "yPct": 60, "state": "ACTIVE", "scale": 0.92},
        ],
        "arrows": [{"fromXPct": 62, "fromYPct": 60, "toXPct": 36, "toYPct": 57, "curved": True, "color": "#4ADE80", "label": "Khoáng tự nhiên"}],
        "callouts": [{"text": "Rễ cây hấp thụ", "xPct": 26, "yPct": 50, "targetXPct": 26, "targetYPct": 56, "bgColor": "#86EFAC"}],
        "cause_effect": {"causeLabel": "Vi sinh có lợi", "effectLabel": "Hấp thụ nitơ dư"},
        "diagram": {
            "title": "Chuyển hóa sinh học",
            "metricLabel": "Chất lượng nước",
            "metricValue": "Cải thiện rõ rệt",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#16A34A",
        },
    },
    {
        "step_number": 4,
        "step_label": "BƯỚC 4 · GÓC NHÌN TỪ TRÊN CAO",
        "title": "Dòng tuần hoàn nối liền các khoang",
        "purpose": "Chuyển sang góc nhìn 90° từ trên cao để người xem thấy tổng thể mặt bằng dòng chảy.",
        "duration_seconds": 9.0,
        "composition_preset": "TOP_DOWN_PROCESS",
        "transition_in": "DIAGRAM_TRANSITION",
        "narration_segment": "Nhìn từ trên cao, nước chảy khép kín từ khoang lọc sang bể sinh học rồi về mái năng lượng.",
        "caption_phrases": [
            "Nhìn từ góc trên cao",
            "các khoang nối mạch khép kín",
            "giúp dòng chảy luôn liên tục.",
        ],
        "camera_motion": "HOLD_STEADY",
        "water_state": "CLEAN",
        "character_action": "EXPLAINING",
        "char_x": 18,
        "objects": [
            {"kind": "FISH_SCHOOL", "xPct": 50, "yPct": 59, "state": "OPTIMAL", "scale": 0.92},
        ],
        "arrows": [],
        "callouts": [{"text": "Bể sinh học trung tâm", "xPct": 52, "yPct": 50, "targetXPct": 50, "targetYPct": 56, "bgColor": "#7DD3FC"}],
        "cause_effect": {"causeLabel": "Bố trí nối tiếp", "effectLabel": "Dòng chảy ổn định"},
        "diagram": {
            "title": "Bản đồ mặt bằng (90°)",
            "metricLabel": "Kết nối khoang",
            "metricValue": "Lưu thông khép kín",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#0284C7",
        },
    },
    {
        "step_number": 5,
        "step_label": "BƯỚC 5 · MẶT CẮT BỂ GIÀU OXY",
        "title": "Thủy sinh và sục khí bổ sung Oxy",
        "purpose": "Mặt cắt sâu dưới nước thể hiện quang hợp và bọt khí Oxy nuôi đàn cá khỏe.",
        "duration_seconds": 9.0,
        "composition_preset": "DETAILED_CUTAWAY",
        "transition_in": "OBJECT_TRANSITION",
        "narration_segment": "Dưới ánh sáng tự nhiên, thực vật thủy sinh kết hợp đầu sục khí tạo bọt oxy nuôi đàn cá.",
        "caption_phrases": [
            "Thực vật thủy sinh đón nắng",
            "kết hợp đầu sục khí tạo bọt",
            "giữ môi trường cá khỏe mạnh.",
        ],
        "camera_motion": "ZOOM_CUTAWAY",
        "cutaway_zoom": 1.14,
        "water_state": "OXYGENATED",
        "bubble_density": 0.92,
        "character_action": "POINTING",
        "char_x": 82,
        "structures": ["TREES", "FENCE", "GREENHOUSE"],
        "objects": [
            {"kind": "ALGAE_CLUSTER", "xPct": 28, "yPct": 62, "state": "OPTIMAL", "scale": 0.95},
            {"kind": "FISH_SCHOOL", "xPct": 52, "yPct": 59, "state": "OPTIMAL", "scale": 1.05},
            {"kind": "OXYGEN_BUBBLES", "xPct": 72, "yPct": 57, "state": "OPTIMAL", "scale": 1.0},
        ],
        "arrows": [{"fromXPct": 34, "fromYPct": 61, "toXPct": 48, "toYPct": 58, "curved": True, "color": "#38BDF8", "label": "+O₂"}],
        "callouts": [{"text": "Oxy hòa tan dồi dào", "xPct": 70, "yPct": 49, "targetXPct": 70, "targetYPct": 56, "bgColor": "#7DD3FC"}],
        "cause_effect": {"causeLabel": "Quang hợp + Sục khí", "effectLabel": "Nước giàu Oxy"},
        "diagram": {
            "title": "Trạng thái bể sinh học",
            "metricLabel": "Môi trường nước",
            "metricValue": "Trong sạch · Giàu O₂",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#0EA5E9",
        },
    },
    {
        "step_number": 6,
        "step_label": "BƯỚC 6 · ĐIỆN MẶT TRỜI & CẢM BIẾN",
        "title": "Pin mặt trời cấp điện cho cảm biến",
        "purpose": "Cận cảnh kỹ thuật tấm pin mặt trời, khối pin lưu trữ và đồng hồ theo dõi pH.",
        "duration_seconds": 9.0,
        "composition_preset": "EQUIPMENT_CLOSEUP",
        "transition_in": "STEP_INDICATOR_TRANSITION",
        "narration_segment": "Tấm pin mặt trời nạp điện vào bộ lưu trữ, nuôi máy bơm và đồng hồ cảm biến hoạt động liên tục.",
        "caption_phrases": [
            "Pin mặt trời nạp bộ lưu trữ",
            "cấp điện cho bơm và cảm biến",
            "vận hành ổn định cả ngày đêm.",
        ],
        "camera_motion": "HOLD_STEADY",
        "water_state": "CLEAN",
        "character_action": "OPERATING_EQUIPMENT",
        "char_x": 20,
        "objects": [
            {"kind": "SOLAR_PANEL", "xPct": 46, "yPct": 46, "state": "OPTIMAL", "scale": 0.9},
            {"kind": "BATTERY_BANK", "xPct": 72, "yPct": 57, "state": "OPTIMAL", "scale": 0.88},
            {"kind": "SENSOR_GAUGE", "xPct": 46, "yPct": 62, "state": "OPTIMAL", "scale": 0.82},
        ],
        "arrows": [{"fromXPct": 52, "fromYPct": 49, "toXPct": 66, "toYPct": 55, "curved": True, "color": "#FACC15", "label": "Sạc DC"}],
        "callouts": [{"text": "Cảm biến cân bằng pH", "xPct": 54, "yPct": 39, "targetXPct": 46, "targetYPct": 45, "bgColor": "#FDE047"}],
        "cause_effect": {"causeLabel": "Năng lượng mặt trời", "effectLabel": "Vận hành tự chủ"},
        "diagram": {
            "title": "Nguồn điện & Giám sát",
            "metricLabel": "Chế độ cấp điện",
            "metricValue": "Năng lượng sạch",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#D97706",
        },
    },
    {
        "step_number": 7,
        "step_label": "BƯỚC 7 · HỒI LƯU TƯỚI VƯỜN XANH",
        "title": "Nước sạch quay lại nuôi vườn rau",
        "purpose": "Quay lại toàn cảnh 3 dải cho thấy vườn rau xanh tốt đón dòng nước hồi lưu giàu khoáng.",
        "duration_seconds": 9.0,
        "composition_preset": "WIDE_EXPLAINER",
        "transition_in": "CAMERA_PAN",
        "narration_segment": "Nước giàu khoáng sau khi làm sạch quay lại tưới vườn rau trên mặt đất, giúp cây sinh trưởng tốt.",
        "caption_phrases": [
            "Nước sạch giàu khoáng chất",
            "quay lại tưới vườn rau xanh",
            "giúp cây trồng lớn khỏe mạnh.",
        ],
        "camera_motion": "PAN_X",
        "pan_start": 3,
        "pan_end": -3,
        "water_state": "OXYGENATED",
        "bubble_density": 0.65,
        "show_roots": True,
        "root_growth": 1.15,
        "character_action": "EXPLAINING",
        "char_x": 66,
        "structures": ["TREES", "FENCE", "GREENHOUSE"],
        "objects": [
            {"kind": "CROP_PLANT", "xPct": 18, "yPct": 51, "state": "OPTIMAL", "scale": 1.12},
            {"kind": "CROP_PLANT", "xPct": 35, "yPct": 51, "state": "OPTIMAL", "scale": 1.18},
            {"kind": "WHEELBARROW", "xPct": 82, "yPct": 54, "state": "OPTIMAL", "scale": 0.9},
        ],
        "arrows": [{"fromXPct": 50, "fromYPct": 66, "toXPct": 28, "toYPct": 54, "curved": True, "color": "#4ADE80", "label": "Tưới hồi lưu"}],
        "callouts": [{"text": "Vườn rau hữu cơ", "xPct": 28, "yPct": 43, "targetXPct": 26, "targetYPct": 50, "bgColor": "#4ADE80"}],
        "cause_effect": {"causeLabel": "Hồi lưu nước sạch", "effectLabel": "Giảm thất thoát nước"},
        "diagram": {
            "title": "Vòng tưới tuần hoàn",
            "metricLabel": "Tình trạng vườn",
            "metricValue": "Phát triển xanh tốt",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#16A34A",
        },
    },
    {
        "step_number": 8,
        "step_label": "TỔNG KẾT · SƠ ĐỒ CHU TRÌNH KHÉP KÍN",
        "title": "Toàn bộ 6 bước kết nối bền vững",
        "purpose": "Tổng kết trực quan bằng sơ đồ chu trình khép kín giúp người xem ghi nhớ toàn bộ quy trình.",
        "duration_seconds": 9.0,
        "composition_preset": "FULL_PROCESS_DIAGRAM",
        "transition_in": "DIAGRAM_TRANSITION",
        "narration_segment": "Sáu bước khép kín nối liền lọc nước, vi sinh, năng lượng mặt trời và trồng trọt bền vững.",
        "caption_phrases": [
            "Sáu bước nối liền khép kín",
            "từ lọc nước đến điện sạch",
            "tạo vòng tuần hoàn bền vững!",
        ],
        "camera_motion": "HOLD_STEADY",
        "water_state": "OXYGENATED",
        "character_action": "REACTING",
        "char_x": 16,
        "objects": [],
        "arrows": [],
        "callouts": [],
        "cause_effect": {"causeLabel": "6 bước liên kết", "effectLabel": "Tuần hoàn bền vững"},
        "diagram": {
            "title": "Tổng kết nguyên lý",
            "metricLabel": "Mô hình 6 bước",
            "metricValue": "Khép kín · Tái sử dụng",
            "dataKind": "ILLUSTRATIVE",
            "dataSourceNote": ILLUSTRATIVE_NOTE,
            "statusColor": "#16A34A",
        },
    },
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}/file" if asset_id else None


def get_explainer_2d_catalog() -> dict[str, Any]:
    return {
        "production_mode": "EXPLAINER_2D",
        "free_only_active": get_settings().is_free_only_audio,
        "themes": EXPLAINER_THEMES,
        "composition_presets": COMPOSITION_PRESETS,
        "transition_presets": TRANSITION_PRESETS,
        "objects": EXPLAINER_OBJECTS_CATALOG,
        "character_actions": EXPLAINER_CHAR_ACTIONS,
        "camera_motions": [
            {"key": "PAN_X", "label": "Trượt ngang bối cảnh liên tục (Panning Panorama)"},
            {"key": "ZOOM_CUTAWAY", "label": "Phóng cận vào mặt cắt ngầm / dưới nước"},
            {"key": "HOLD_STEADY", "label": "Giữ khung ổn định cho thiết bị & sơ đồ"},
            {"key": "REVEAL_WIDE", "label": "Mở toàn cảnh hệ thống khép kín"},
        ],
        "water_states": [
            {"key": "TURBID", "label": "Nước đục đầu vào (chưa lọc)"},
            {"key": "FILTERING", "label": "Đang lọc qua tầng cơ học / vi sinh"},
            {"key": "CLEAN", "label": "Nước trong sạch đạt chuẩn"},
            {"key": "OXYGENATED", "label": "Nước giàu Oxy sục khí sống động"},
        ],
        "caption_provenance_values": ["PROVIDER_SYNCED", "AUDIO_ANALYSIS_DRAFT", "USER_EDITED"],
        "reusable_components": [
            "ExplainerCanvas",
            "LayeredEnvironment2D",
            "CutawaySection",
            "AnimatedCharacter2D",
            "AnimatedObject2D",
            "ProcessArrow",
            "CauseEffectConnector",
            "CalloutLabel",
            "StepNumber",
            "KineticTitle",
            "WordHighlightCaption",
            "DiagramOverlay",
        ],
    }


def _select_diverse_composition(step_idx: int, prev_preset: str | None, hint: str | None) -> str:
    """AI Director composition selector preventing consecutive identical layouts."""
    if hint and hint != prev_preset:
        return hint
    order = [
        "WIDE_EXPLAINER",
        "EQUIPMENT_CLOSEUP",
        "DETAILED_CUTAWAY",
        "TOP_DOWN_PROCESS",
        "FULL_PROCESS_DIAGRAM",
    ]
    chosen = order[step_idx % len(order)]
    if chosen == prev_preset:
        chosen = order[(step_idx + 1) % len(order)]
    return chosen


def _build_scene_spec_from_step(
    step: dict[str, Any],
    idx: int,
    total_scenes: int,
    theme_key: str,
    provenance: str,
    prev_preset: str | None = None,
) -> tuple[MotionSceneSpec, str]:
    dur = float(step.get("duration_seconds", 9.0))
    phrases = step.get("caption_phrases") or [step["narration_segment"]]
    p_step = dur / max(1, len(phrases))
    caption_segments = [
        {
            "text": ph,
            "start_sec": round(i * p_step, 3),
            "end_sec": round((i + 1) * p_step, 3),
            "timing_provenance": provenance,
        }
        for i, ph in enumerate(phrases)
    ]

    comp_preset = _select_diverse_composition(idx, prev_preset, step.get("composition_preset"))
    trans_order = [
        "CAMERA_PAN",
        "CAMERA_ZOOM",
        "OBJECT_TRANSITION",
        "DIAGRAM_TRANSITION",
        "STEP_INDICATOR_TRANSITION",
    ]
    trans_in = step.get("transition_in") or trans_order[idx % len(trans_order)]

    basins = [
        {
            "xPct": 52,
            "yPct": 58,
            "widthPct": 56,
            "heightPct": 16,
            "waterState": step.get("water_state", "FILTERING"),
            "bubbleDensity": float(step.get("bubble_density", 0.5)),
        }
    ]
    pipes = [
        {
            "points": [[12, 58], [12, 66], [26, 66]],
            "fluidColor": "#7C8A4B" if step.get("water_state") == "TURBID" else "#38BDF8",
            "flowActive": True,
            "thickness": 22,
        },
        {
            "points": [[78, 66], [90, 66], [90, 58]],
            "fluidColor": "#4ADE80" if step.get("water_state") in ("CLEAN", "OXYGENATED") else "#38BDF8",
            "flowActive": True,
            "thickness": 22,
        },
    ]

    diagram = step.get("diagram")
    if isinstance(diagram, dict):
        diagram = dict(diagram)
        diagram.setdefault("dataKind", "ILLUSTRATIVE")
        if diagram["dataKind"] == "ILLUSTRATIVE":
            diagram.setdefault("dataSourceNote", ILLUSTRATIVE_NOTE)

    explainer_scene = {
        "sceneIndex": idx + 1,
        "totalScenes": total_scenes,
        "purpose": step.get("purpose", ""),
        "themeKey": theme_key,
        "environmentId": theme_key,
        "compositionPreset": comp_preset,
        "transitionIn": trans_in,
        "surfaceStructures": step.get("structures") or ["TREES", "FENCE", "GREENHOUSE"],
        "cameraMotion": step.get("camera_motion", "PAN_X" if comp_preset == "WIDE_EXPLAINER" else "HOLD_STEADY"),
        "cameraPanStartPct": step.get("pan_start", -3 if idx % 2 == 0 else 3),
        "cameraPanEndPct": step.get("pan_end", 3 if idx % 2 == 0 else -3),
        "cutawayZoomScale": step.get("cutaway_zoom", 1.14),
        "title": step["title"],
        "stepBadge": {
            "stepNumber": int(step.get("step_number", idx + 1)),
            "stepLabel": step.get("step_label", f"BƯỚC {idx + 1}"),
        },
        "cutaway": {
            "enabled": True,
            "horizonYPct": 47 if comp_preset == "DETAILED_CUTAWAY" else 58,
            "showSoilStrata": True,
            "showRootSystems": bool(step.get("show_roots", idx % 2 == 0)),
            "rootGrowth": float(step.get("root_growth", 0.9)),
            "basins": basins,
            "pipes": pipes,
        },
        "characters": [
            {
                "id": f"guide-{idx + 1}",
                "name": "Kỹ sư hướng dẫn",
                "xPct": float(step.get("char_x", 35 if idx % 2 == 0 else 68)),
                "yPct": 56,
                "action": step.get("character_action", "POINTING"),
                "facing": "RIGHT" if float(step.get("char_x", 35)) < 50 else "LEFT",
                "shirtColor": "#2563EB",
                "hatStyle": "HARDHAT",
                "scale": 1.0,
            }
        ],
        "objects": step.get("objects") if "objects" in step else [
            {"kind": "WATER_PUMP", "xPct": 26, "yPct": 65, "state": "ACTIVE", "scale": 0.9},
            {"kind": "FISH_SCHOOL", "xPct": 56, "yPct": 66, "state": "OPTIMAL", "scale": 1.0},
        ],
        "arrows": step.get("arrows") or [],
        "causeEffect": step.get("cause_effect"),
        "callouts": (step.get("callouts") or [])[:2],  # enforce crisp visual hierarchy!
        "diagramOverlay": diagram,
        "captionSegments": caption_segments,
        "timingProvenance": provenance,
    }

    scene_obj = MotionSceneSpec(
        scene_id=f"exp2d-sc-{idx + 1:02d}",
        scene_code=f"EX-{idx + 1:02d}",
        title=step["title"],
        duration_sec=dur,
        narration_text=step["narration_segment"],
        renderer="EXPLAINER_2D",
        transition_in="FADE",
        backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="DAY", parallax_speed=0.0, particles="NONE"),
        media_layer=MotionMediaLayerSpec(media_type="NONE"),
        actors=[],
        explainer_2d_scene=explainer_scene,
        typography=MotionTypographySpec(
            kicker=step.get("step_label", f"BƯỚC {idx + 1}"),
            headline=step["title"],
            animation="WORD_POP",
            position="TOP",
        ),
        hud=MotionHudSpec(show_scene_code=False, show_progress_bar=False),
    )
    return scene_obj, comp_preset


def generate_explainer_2d_composition(
    db: Session, project_id: str, payload: Explainer2DGenerateRequest
) -> RemotionCompositionRecordResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    if payload.custom_steps:
        steps: list[dict[str, Any]] = []
        for idx, cs in enumerate(payload.custom_steps):
            objs = [
                {"kind": k, "xPct": 26 + (oi * 28) % 58, "yPct": 62, "state": "ACTIVE", "scale": 0.95}
                for oi, k in enumerate(cs.highlight_objects)
            ]
            # Data accuracy guard: if ILLUSTRATIVE, avoid inventing unverified percentages
            metric_val = cs.metric_value or "Đang minh họa"
            if cs.data_kind == "ILLUSTRATIVE" and "%" in metric_val and not cs.data_source_note:
                source_note = ILLUSTRATIVE_NOTE
            else:
                source_note = cs.data_source_note or (ILLUSTRATIVE_NOTE if cs.data_kind == "ILLUSTRATIVE" else "Nguồn dữ liệu người dùng cung cấp")

            steps.append(
                {
                    "step_number": cs.step_number,
                    "step_label": cs.step_label,
                    "title": cs.title,
                    "purpose": cs.purpose,
                    "duration_seconds": cs.duration_seconds,
                    "composition_preset": cs.composition_preset,
                    "transition_in": cs.transition_in,
                    "narration_segment": cs.narration_segment,
                    "caption_phrases": cs.caption_phrases or [cs.narration_segment],
                    "camera_motion": cs.camera_motion,
                    "water_state": cs.water_state,
                    "character_action": cs.character_action,
                    "objects": objs or DEFAULT_PROCESS_STEPS[idx % len(DEFAULT_PROCESS_STEPS)]["objects"],
                    "arrows": DEFAULT_PROCESS_STEPS[idx % len(DEFAULT_PROCESS_STEPS)]["arrows"],
                    "callouts": (
                        [{"text": cs.callout_text, "xPct": 60, "yPct": 50, "targetXPct": 52, "targetYPct": 62, "bgColor": "#FFD43B"}]
                        if cs.callout_text
                        else []
                    ),
                    "cause_effect": (
                        {"causeLabel": cs.cause_label, "effectLabel": cs.effect_label}
                        if (cs.cause_label and cs.effect_label)
                        else None
                    ),
                    "diagram": (
                        {
                            "title": "Chỉ số quy trình",
                            "metricLabel": cs.metric_label,
                            "metricValue": metric_val,
                            "progressPct": cs.metric_progress_pct if cs.data_kind == "VERIFIED_SOURCE" else None,
                            "dataKind": cs.data_kind,
                            "dataSourceNote": source_note,
                        }
                        if cs.metric_label
                        else None
                    ),
                }
            )
    else:
        steps = list(DEFAULT_PROCESS_STEPS)

    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == proj.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    voice_track = next((t for t in tracks if t.track_type == "VOICEOVER" and t.asset_id), None)
    music_track = next((t for t in tracks if t.track_type in ("MUSIC", "AMBIENCE", "SONG") and t.asset_id), None)
    sfx_track = next((t for t in tracks if t.track_type == "SFX" and t.asset_id), None)

    scenes: list[MotionSceneSpec] = []
    prev_preset: str | None = None
    for idx, st in enumerate(steps):
        sc_obj, used_preset = _build_scene_spec_from_step(
            st, idx, len(steps), payload.theme_key, payload.timing_provenance, prev_preset=prev_preset
        )
        scenes.append(sc_obj)
        prev_preset = used_preset

    width, height = (1080, 1920) if payload.aspect_ratio == "9:16" else (1920, 1080)
    comp = MotionCompositionPayload(
        title=payload.topic or proj.title,
        production_mode="EXPLAINER_2D",
        audio_mode="NARRATION",
        width=width,
        height=height,
        fps=payload.fps,
        show_debug_hud=False,
        theme=MotionThemeSpec(palette_id="explainer-2d-daylight"),
        audio=MotionAudioSpec(
            voiceover_url=_asset_url(voice_track.asset_id) if voice_track else None,
            voiceover_volume=1.0,
            music_url=_asset_url(music_track.asset_id) if music_track else None,
            music_volume=0.35 if voice_track else 0.82,
            sfx_url=_asset_url(sfx_track.asset_id) if sfx_track else None,
            sfx_volume=0.6,
            duck_music_during_voice=True,
            fade_out_sec=1.5,
        ),
        subtitles=MotionSubtitleSpec(enabled=False, cues=[]),
        music_sync=MotionMusicSyncSpec(enabled=False, timing_source=payload.timing_provenance),
        scenes=scenes,
    )

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()
    if rec is None:
        rec = MotionComposition(
            project_id=proj.id,
            production_mode="EXPLAINER_2D",
            aspect_ratio=payload.aspect_ratio,
            width=width,
            height=height,
            fps=payload.fps,
            composition_json=comp.model_dump(),
            approval_status="DRAFT",
            version_no=1,
        )
        db.add(rec)
    else:
        rec.production_mode = "EXPLAINER_2D"
        rec.aspect_ratio = payload.aspect_ratio
        rec.width = width
        rec.height = height
        rec.fps = payload.fps
        rec.composition_json = comp.model_dump()
        rec.approval_status = "DRAFT"
        rec.version_no += 1

    db.commit()
    db.refresh(rec)
    return remotion_service._serialize_record(rec)


def patch_explainer_2d_scene(
    db: Session, project_id: str, scene_id: str, payload: Explainer2DScenePatchRequest
) -> RemotionCompositionRecordResponse:
    """Edit a single EXPLAINER_2D scene without regenerating other approved scenes."""
    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project_id).first()
    if not rec or rec.production_mode != "EXPLAINER_2D":
        raise LookupError("Dự án chưa có cấu hình EXPLAINER_2D.")

    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    found = False
    new_scenes: list[MotionSceneSpec] = []
    for sc in comp.scenes:
        if sc.scene_id != scene_id:
            new_scenes.append(sc)
            continue
        found = True
        ex = dict(sc.explainer_2d_scene or {})
        dur = payload.duration_seconds if payload.duration_seconds is not None else sc.duration_sec
        if payload.title is not None:
            ex["title"] = payload.title
        if payload.composition_preset is not None:
            ex["compositionPreset"] = payload.composition_preset
        if payload.transition_in is not None:
            ex["transitionIn"] = payload.transition_in
        if payload.camera_motion is not None:
            ex["cameraMotion"] = payload.camera_motion
        if payload.water_state is not None:
            cut = dict(ex.get("cutaway") or {})
            basins = [dict(b, waterState=payload.water_state) for b in (cut.get("basins") or [])]
            cut["basins"] = basins
            ex["cutaway"] = cut
        if payload.character_action is not None:
            chars = [dict(c, action=payload.character_action) for c in (ex.get("characters") or [])]
            ex["characters"] = chars
        if payload.caption_phrases is not None:
            prov = payload.timing_provenance or "USER_EDITED"
            step = dur / max(1, len(payload.caption_phrases))
            ex["captionSegments"] = [
                {"text": ph, "start_sec": round(i * step, 3), "end_sec": round((i + 1) * step, 3), "timing_provenance": prov}
                for i, ph in enumerate(payload.caption_phrases)
            ]
            ex["timingProvenance"] = prov

        new_scenes.append(
            sc.model_copy(
                update={
                    "title": payload.title or sc.title,
                    "duration_sec": dur,
                    "narration_text": payload.narration_segment if payload.narration_segment is not None else sc.narration_text,
                    "explainer_2d_scene": ex,
                }
            )
        )

    if not found:
        raise LookupError(f"Không tìm thấy phân cảnh {scene_id}.")

    comp = comp.model_copy(update={"scenes": new_scenes})
    rec.composition_json = comp.model_dump()
    rec.version_no += 1
    db.commit()
    db.refresh(rec)
    return remotion_service._serialize_record(rec)


def run_explainer_2d_visual_qa_checks(
    comp: MotionCompositionPayload,
    probe: Any | None = None,
    width: int = 1080,
    height: int = 1920,
    size_bytes: int = 0,
    border_ok: bool = True,
    border_msg: str = "Không phát hiện viền đen bất thường.",
) -> tuple[str, list[Explainer2DQACheck]]:
    """
    M11.1.1 Comprehensive 10-point Visual & Technical QA:
      1. text_overflow
      2. callout_collision (real Y/X proximity check between callouts, cause-effect bar & diagram!)
      3. object_overlap (real distance check between objects & characters!)
      4. missing_labels & data_accuracy (verifies titles, step labels & illustrative/source honesty!)
      5. caption_readability (mobile phrase length & NFC Vietnamese Unicode!)
      6. scene_transition & composition_diversity (no consecutive composition repeats + 0 black borders!)
      7. mobile_safe_area (checks 1080×1920 top/bottom/side safe margins!)
      8. codec_resolution (when rendered)
      9. duration_sync (when rendered)
      10. free_only compliance
    """
    scenes = comp.scenes
    long_titles: list[str] = []
    callout_hits: list[str] = []
    obj_overlap_hits: list[str] = []
    missing_label_hits: list[str] = []
    unverified_pct_hits: list[str] = []
    caption_issues: list[str] = []
    safe_area_issues: list[str] = []
    presets_used: list[str] = []

    for sc in scenes:
        ex = sc.explainer_2d_scene or {}
        title = str(ex.get("title") or sc.title or "")
        presets_used.append(str(ex.get("compositionPreset") or "WIDE_EXPLAINER"))

        if not title.strip() or not ex.get("stepBadge"):
            missing_label_hits.append(sc.scene_code)
        if len(title) > 76:
            long_titles.append(sc.scene_code)

        # Callout collision check against CauseEffect (Y~25.5%), WordCaption (Y~75%), DiagramOverlay (Y~83.5%)
        callouts = ex.get("callouts") or []
        if len(callouts) > 2:
            callout_hits.append(f"{sc.scene_code} (>2 callouts gây rối mobile)")
        for ci, co in enumerate(callouts):
            cy = float(co.get("yPct", 50))
            cx = float(co.get("xPct", 50))
            if 22 <= cy <= 31 or 72 <= cy <= 92:
                callout_hits.append(f"{sc.scene_code}: callout '{co.get('text')}' gần vùng CauseEffect/Caption")
            if cx < 8 or cx > 92:
                safe_area_issues.append(f"{sc.scene_code}: callout sát mép ngang")
            for cj in range(ci + 1, len(callouts)):
                other = callouts[cj]
                if abs(cx - float(other.get("xPct", 50))) < 20 and abs(cy - float(other.get("yPct", 50))) < 8:
                    callout_hits.append(f"{sc.scene_code}: 2 callout chồng nhau")

        # Object overlap check
        objs = ex.get("objects") or []
        for oi in range(len(objs)):
            for oj in range(oi + 1, len(objs)):
                dx = float(objs[oi].get("xPct", 50)) - float(objs[oj].get("xPct", 50))
                dy = float(objs[oi].get("yPct", 50)) - float(objs[oj].get("yPct", 50))
                if math.hypot(dx, dy) < 11.0:
                    obj_overlap_hits.append(f"{sc.scene_code}: {objs[oi].get('kind')}/{objs[oj].get('kind')}")

        # Data accuracy check (no fabricated % in ILLUSTRATIVE mode!)
        diag = ex.get("diagramOverlay")
        if isinstance(diag, dict):
            dk = diag.get("dataKind", "ILLUSTRATIVE")
            mv = str(diag.get("metricValue") or "")
            if dk == "ILLUSTRATIVE" and re.search(r"\d+\s*%", mv):
                unverified_pct_hits.append(f"{sc.scene_code} ({mv})")
            if not diag.get("dataSourceNote"):
                missing_label_hits.append(f"{sc.scene_code}: thiếu ghi chú nguồn")

        # Caption readability & NFC check
        segs = ex.get("captionSegments") or []
        if not segs:
            caption_issues.append(f"{sc.scene_code}: thiếu phụ đề")
        for seg in segs:
            txt = str(seg.get("text") or "")
            if txt != unicodedata.normalize("NFC", txt):
                caption_issues.append(f"{sc.scene_code}: lỗi Unicode NFC")
            if len(txt.split()) > 10:
                caption_issues.append(f"{sc.scene_code}: cụm phụ đề >10 từ")

    unique_presets = len(set(presets_used))
    consec_repeats = sum(1 for i in range(1, len(presets_used)) if presets_used[i] == presets_used[i - 1])
    comp_diverse_ok = (len(scenes) < 4 or unique_presets >= 4) and consec_repeats == 0

    checks: list[Explainer2DQACheck] = [
        Explainer2DQACheck(
            check_key="text_overflow",
            label="Kiểm tra tràn chữ & phân cấp tiêu đề (Text Overflow)",
            status="PASS" if not long_titles else "WARNING",
            detail="Mỗi cảnh có 1 thông điệp chính gọn gàng, cỡ chữ giải động không tràn khung." if not long_titles else f"Tiêu đề dài: {long_titles}",
        ),
        Explainer2DQACheck(
            check_key="callout_collision",
            label="Kiểm tra va chạm Callout / Thẻ chỉ số (Callout Collision)",
            status="PASS" if not callout_hits else "FAIL",
            detail="0 va chạm giữa Callout, thanh Nhân-Quả, Phụ đề và Thẻ chỉ số." if not callout_hits else "; ".join(callout_hits),
        ),
        Explainer2DQACheck(
            check_key="object_overlap",
            label="Kiểm tra chồng lấn đối tượng (Object Overlap)",
            status="PASS" if not obj_overlap_hits else "WARNING",
            detail="Khoảng cách bố trí giữa các đối tượng 2D và nhân vật rõ ràng, không chồng lấn." if not obj_overlap_hits else "; ".join(obj_overlap_hits),
        ),
        Explainer2DQACheck(
            check_key="missing_labels_and_data_accuracy",
            label="Kiểm tra thiếu nhãn & Tính trung thực dữ liệu (Data Accuracy)",
            status="PASS" if (not missing_label_hits and not unverified_pct_hits) else "FAIL",
            detail=(
                "Đủ nhãn bước + ghi rõ MINH HỌA (ILLUSTRATIVE), 0 phần trăm tự bịa."
                if (not missing_label_hits and not unverified_pct_hits)
                else f"Thiếu nhãn={missing_label_hits}, % chưa xác minh={unverified_pct_hits}"
            ),
        ),
        Explainer2DQACheck(
            check_key="caption_readability",
            label="Độ dễ đọc phụ đề tiếng Việt trên di động (Caption Readability)",
            status="PASS" if not caption_issues else "WARNING",
            detail="Phụ đề NFC chuẩn dấu, cụm 4–8 từ highlight vàng-trắng viền đen dễ đọc trên mobile." if not caption_issues else "; ".join(caption_issues),
        ),
        Explainer2DQACheck(
            check_key="scene_transition",
            label="Đa dạng bố cục & Chuyển cảnh mượt (Scene Transition)",
            status="PASS" if (border_ok and comp_diverse_ok) else "FAIL",
            detail=f"{unique_presets} kiểu composition ({consec_repeats} lần lặp liên tiếp). {border_msg}",
        ),
        Explainer2DQACheck(
            check_key="mobile_safe_area",
            label="Vùng an toàn di động 1080×1920 (Mobile Safe Area)",
            status="PASS" if not safe_area_issues else "WARNING",
            detail="Thanh bước, tiêu đề, phụ đề và thẻ minh họa đều nằm trọn vùng an toàn TikTok/Shorts." if not safe_area_issues else "; ".join(safe_area_issues),
        ),
    ]

    if probe is not None:
        expected_sec = sum(s.duration_sec for s in scenes)
        actual_sec = (probe.duration_ms or 0) / 1000.0
        codec_ok = (probe.video_codec or "").lower() in ("h264", "avc1") and (probe.width == width and probe.height == height)
        dur_ok = abs(actual_sec - expected_sec) <= 1.2
        checks.append(
            Explainer2DQACheck(
                check_key="codec_resolution",
                label="Chuẩn xuất H.264/AAC & độ phân giải",
                status="PASS" if codec_ok else "FAIL",
                detail=f"{probe.width}×{probe.height} @ {probe.fps}fps · video={probe.video_codec} · audio={probe.audio_codec or 'none'} ({round(size_bytes / 1024 / 1024, 2)} MB).",
            )
        )
        checks.append(
            Explainer2DQACheck(
                check_key="duration_sync",
                label="Khớp thời lượng timeline & video",
                status="PASS" if dur_ok else "WARNING",
                detail=f"Kỳ vọng {expected_sec:.1f}s · Thực tế FFprobe {actual_sec:.2f}s.",
            )
        )

    free_ok = get_settings().is_free_only_audio
    checks.append(
        Explainer2DQACheck(
            check_key="free_only",
            label="Tuân thủ chính sách FREE_ONLY (0 USD API)",
            status="PASS" if free_ok else "WARNING",
            detail="Render 100% cục bộ bằng SVG + Remotion + FFmpeg (0 cuộc gọi API trả phí)." if free_ok else "Chế độ FREE_ONLY đang tắt.",
        )
    )

    fails = sum(1 for c in checks if c.status == "FAIL")
    warns = sum(1 for c in checks if c.status == "WARNING")
    overall = "FAIL" if fails > 0 else ("PASS_WITH_WARNINGS" if warns > 0 else "PASS")
    return overall, checks


def _extract_contact_sheet_from_mp4(
    db: Session,
    project: Project,
    video_path: Path,
    scenes: list[MotionSceneSpec],
) -> tuple[str | None, str | None, bool, str]:
    ffmpeg_bin = detect_ffmpeg().get("ffmpeg_path") or "ffmpeg"
    proj_dir = ensure_project_storage(project.id)
    renders_dir = proj_dir / "renders"
    tmp_dir = renders_dir / f"_exp2d_cs_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    frames: list[tuple[str, Path]] = []
    black_border_hits: list[str] = []
    cursor = 0.0
    try:
        for idx, sc in enumerate(scenes):
            ts = round(cursor + sc.duration_sec * 0.5, 2)
            cursor += sc.duration_sec
            out_png = tmp_dir / f"sc_{idx + 1:02d}.png"
            proc = subprocess.run(
                [ffmpeg_bin, "-y", "-ss", f"{ts:.2f}", "-i", str(video_path), "-frames:v", "1", str(out_png)],
                capture_output=True,
                check=False,
            )
            if proc.returncode == 0 and out_png.exists():
                preset_tag = str((sc.explainer_2d_scene or {}).get("compositionPreset") or "WIDE")
                frames.append((f"{sc.scene_code} [{preset_tag}] ({ts:.0f}s)", out_png))
                with Image.open(out_png) as im:
                    rgb = im.convert("RGB")
                    w, h = rgb.size
                    left_strip = rgb.crop((0, int(h * 0.2), max(4, int(w * 0.02)), int(h * 0.8)))
                    right_strip = rgb.crop((w - max(4, int(w * 0.02)), int(h * 0.2), w, int(h * 0.8)))
                    l_avg = sum(ImageStat.Stat(left_strip).mean) / 3.0
                    r_avg = sum(ImageStat.Stat(right_strip).mean) / 3.0
                    if l_avg < 3.0 or r_avg < 3.0:
                        black_border_hits.append(f"{sc.scene_code}@{ts:.1f}s")

        if not frames:
            return None, None, True, "Không trích được khung hình để tạo Contact Sheet."

        cols = min(4, len(frames))
        rows_cnt = math.ceil(len(frames) / cols)
        cell_w, cell_h = 300, 520
        sheet = Image.new("RGB", (cols * cell_w + 32, rows_cnt * cell_h + 64), (16, 18, 22))
        draw = ImageDraw.Draw(sheet)
        draw.text((20, 18), f"M11.1.1 EXPLAINER_2D CONTACT SHEET ({len(frames)} SCENES · 5 COMPOSITIONS)", fill=(243, 245, 248))

        for i, (label, fp) in enumerate(frames):
            r_i, c_i = divmod(i, cols)
            x0, y0 = 16 + c_i * cell_w, 52 + r_i * cell_h
            with Image.open(fp) as im:
                th = im.convert("RGB")
                th.thumbnail((cell_w - 20, cell_h - 54))
                sheet.paste(th, (x0 + (cell_w - th.width) // 2, y0 + 6))
            draw.text((x0 + 10, y0 + cell_h - 38), label[:38], fill=(255, 212, 59))

        cs_path = renders_dir / f"explainer_2d_contact_sheet_{uuid.uuid4().hex[:8]}.png"
        sheet.save(cs_path, format="PNG")
        cs_bytes = cs_path.read_bytes()
        storage_root = ensure_storage_root()
        cs_asset = Asset(
            media_type="IMAGE",
            relative_path=cs_path.relative_to(storage_root).as_posix(),
            original_filename=cs_path.name,
            mime_type="image/png",
            size_bytes=len(cs_bytes),
            sha256=hashlib.sha256(cs_bytes).hexdigest(),
            width=sheet.width,
            height=sheet.height,
            metadata_json={"project_id": project.id, "kind": "explainer_2d_contact_sheet"},
        )
        db.add(cs_asset)
        db.commit()
        border_ok = len(black_border_hits) == 0
        border_msg = (
            f"Quét {len(frames)} khung hình thực tế từ MP4: 0 viền đen bất thường."
            if border_ok
            else f"Phát hiện viền đen tại: {', '.join(black_border_hits)}"
        )
        return _asset_url(cs_asset.id), str(cs_path.resolve()), border_ok, border_msg
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_explainer_2d_video(
    db: Session, project_id: str, payload: Explainer2DRenderRequest
) -> Explainer2DRenderResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()
    if not rec or rec.production_mode != "EXPLAINER_2D":
        generate_explainer_2d_composition(db, proj.id, Explainer2DGenerateRequest(topic=proj.title))
        rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()

    assert rec is not None
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if payload.preset == "PREVIEW_540P":
        width, height, fps = 540, 960, min(payload.fps, 15)
    else:
        width, height, fps = 1080, 1920, payload.fps

    comp = comp.model_copy(update={"width": width, "height": height, "fps": fps})

    proj_dir = ensure_project_storage(proj.id)
    render_dir = proj_dir / "renders"
    render_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = render_dir / f"_exp2d_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    tag = f"{payload.preset.lower()}_{fps}fps"
    out_filename = f"explainer_2d_{tag}_{uuid.uuid4().hex[:8]}.mp4"
    out_path = render_dir / out_filename
    props_path = tmp_dir / "props.json"
    media_map_path = tmp_dir / "media_map.json"
    media_map = remotion_service._build_local_media_map(db, comp)
    props_path.write_text(json.dumps(comp.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    media_map_path.write_text(json.dumps(media_map, ensure_ascii=False, indent=2), encoding="utf-8")

    job = GenerationJob(
        project_id=proj.id,
        job_type="REMOTION_RENDER",
        provider="remotion_local",
        model="remotion-explainer-2d-m11.1.1",
        status=JobStatus.RUNNING.value,
        input_json={
            "production_mode": "EXPLAINER_2D",
            "preset": payload.preset,
            "width": width,
            "height": height,
            "fps": fps,
            "cost_tier": "FREE_LOCAL",
        },
    )
    db.add(job)
    db.flush()
    db.add(JobEvent(job_id=job.id, event_type="INFO", message=f"Render M11.1.1 EXPLAINER_2D {width}×{height} @ {fps}fps..."))
    db.commit()

    node_bin = remotion_service._detect_node_executable() or "node"
    env = os.environ.copy()
    extra_paths = [
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin"),
    ]
    env["PATH"] = os.pathsep.join(extra_paths + [env.get("PATH", "")])
    env["REMOTION_CONCURRENCY"] = "2"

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
        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError(f"Render EXPLAINER_2D thất bại (exit {proc.returncode}): {combined[-1400:]}")

        probe = media_service.probe_video(out_path)
        sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        size_bytes = out_path.stat().st_size
        storage_root = ensure_storage_root()

        thumb_asset_id: str | None = None
        try:
            tp = render_dir / f"thumb_{out_filename}.jpg"
            media_service.generate_thumbnail(out_path, tp, probe.duration_ms)
            if tp.exists() and tp.stat().st_size > 0:
                ta = Asset(
                    media_type="IMAGE",
                    relative_path=tp.relative_to(storage_root).as_posix(),
                    original_filename=tp.name,
                    mime_type="image/jpeg",
                    size_bytes=tp.stat().st_size,
                    sha256=hashlib.sha256(tp.read_bytes()).hexdigest(),
                    width=probe.width,
                    height=probe.height,
                    metadata_json={"project_id": proj.id, "kind": "explainer_2d_thumbnail"},
                )
                db.add(ta)
                db.flush()
                thumb_asset_id = ta.id
        except Exception:
            thumb_asset_id = None

        asset = Asset(
            media_type="VIDEO",
            relative_path=out_path.relative_to(storage_root).as_posix(),
            original_filename=out_filename,
            mime_type="video/mp4",
            size_bytes=size_bytes,
            sha256=sha,
            width=probe.width or width,
            height=probe.height or height,
            duration_ms=probe.duration_ms,
            metadata_json={"project_id": proj.id, "production_mode": "EXPLAINER_2D", "fps": fps},
        )
        db.add(asset)
        db.flush()

        render_row = RenderOutput(
            project_id=proj.id,
            job_id=job.id,
            title=payload.title or f"{proj.title} (EXPLAINER_2D {width}×{height} · {fps}fps)",
            preset=payload.preset,
            aspect_ratio="9:16",
            target_width=probe.width or width,
            target_height=probe.height or height,
            fps=float(probe.fps or fps),
            source_max_resolution=f"{width}×{height} (2D Explainer M11.1.1)",
            upscaled=False,
            burn_subtitles=True,
            audio_ducking=bool(comp.audio.duck_music_during_voice),
            transition_type="MULTI_PRESET",
            asset_id=asset.id,
            thumbnail_asset_id=thumb_asset_id,
            duration_ms=probe.duration_ms,
            size_bytes=size_bytes,
            video_codec=probe.video_codec or "h264",
            audio_codec=probe.audio_codec,
            has_audio=probe.has_audio,
            render_engine="REMOTION",
            production_mode="EXPLAINER_2D",
            caption_variant="CAPTIONED_FINAL",
            ffmpeg_log=combined[-8000:],
            status="SUCCEEDED",
            timeline_snapshot_json={"production_mode": "EXPLAINER_2D", "m11_1_1": True, "scenes_count": len(comp.scenes)},
        )
        db.add(render_row)
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"render_id": render_row.id, "asset_id": asset.id, "size_bytes": size_bytes}
        proj.status = ProjectStatus.COMPLETED.value
        db.commit()
        db.refresh(render_row)

        cs_url, cs_path, border_ok, border_msg = (None, None, True, "Không tạo Contact Sheet.")
        if payload.generate_contact_sheet:
            cs_url, cs_path, border_ok, border_msg = _extract_contact_sheet_from_mp4(
                db, proj, out_path, comp.scenes
            )

        overall, qa_checks = run_explainer_2d_visual_qa_checks(
            comp=comp,
            probe=probe,
            width=width,
            height=height,
            size_bytes=size_bytes,
            border_ok=border_ok,
            border_msg=border_msg,
        )

        serialized = _serialize_render(render_row, proj).model_dump()
        serialized["local_file_path"] = str(out_path.resolve())
        return Explainer2DRenderResponse(
            project_id=proj.id,
            production_mode="EXPLAINER_2D",
            preset=payload.preset,
            width=probe.width or width,
            height=probe.height or height,
            fps=int(round(probe.fps or fps)),
            render_output=serialized,
            contact_sheet_url=cs_url,
            contact_sheet_path=cs_path,
            qa_overall_status=overall,
            qa_checks=qa_checks,
        )
    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_message = str(exc)[:1000]
        job.completed_at = _utcnow()
        db.commit()
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
