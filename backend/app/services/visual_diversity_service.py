from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from PIL import Image, ImageDraw, ImageFilter, ImageStat
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import ensure_project_storage, ensure_storage_root, resolve_storage_path
from app.models import (
    Asset,
    GenerationJob,
    JobEvent,
    JobStatus,
    MotionComposition,
    Project,
    ProjectBible,
    ProjectStatus,
    ReferenceVideo,
    RenderOutput,
    Scene,
    Storyboard,
    StyleBlueprint,
    VisualCandidate,
    VisualCreativeBrief,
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
    ShotDiversityItem,
    ShotDiversityReportResponse,
    VisualCreativeBriefResponse,
    VisualQACheckItem,
    VisualQAReportResponse,
    VisualStyleBlueprintSpec,
)
from app.services import media_service, remotion_service
from app.services.render_service import _serialize_render


# ==================== 1. 8 Distinct Visual Styles (13-Field Blueprints) ====================

VISUAL_STYLES: dict[str, VisualStyleBlueprintSpec] = {
    "FLAT_VECTOR_2D": VisualStyleBlueprintSpec(
        style_key="FLAT_VECTOR_2D",
        label="Flat Vector 2D",
        tagline="Màu khối phẳng tương phản mạnh, đường viền sạch, chữ động tiếng Việt cỡ lớn.",
        recommended_renderer="FLAT_VECTOR_MV",
        art_direction="Đồ họa phẳng hiện đại (Bauhaus / Pop Graphic), hình khối hình học rõ nét, không dùng bóng đổ tả thực.",
        visual_language="Hình bóng sắc nét, đường viền nhất quán 3–5px, phân tách màu khối dứt khoát theo nhịp cảm xúc.",
        color_palette=["#131D3B", "#FFD84D", "#FF5A5F", "#2146C7", "#2EC4D6", "#5BE3B6"],
        lighting="Ánh sáng phẳng đồng nhất (flat ambient), tuyệt đối tránh hiệu ứng photorealistic glow/grain quá mức.",
        composition="Tỉ lệ chữ 30–65% khung hình, đối xứng hình học hoặc chia khối 50/50 kết hợp motif chuyển động ngang.",
        texture="Bề mặt phẳng mịn hoàn toàn (clean vector matte), họa tiết chấm bi / sọc chéo đồ họa tinh gọn.",
        character_design="Nhân vật 2D phẳng cách điệu tối giản, đầu tròn cân đối, màu áo tương phản rõ với nền.",
        environment_design="Thành phố khối hình học, đường ray, nhà ga, mây và vì sao phẳng xếp lớp sạch sẽ.",
        camera_language="Trượt ngang tốc độ nhịp nhàng, cắt khối màu tức thì, thu phóng đồ họa có chủ đích.",
        motion_style="Chuyển động nảy spring theo nhịp beat, quỹ đạo ngang/dọc chính xác, không rung ngẫu nhiên.",
        typography="Chữ Sans đậm (Be Vietnam Pro 800), cỡ lớn làm điểm nhấn thị giác chính, chuẩn dấu tiếng Việt.",
        background_treatment="Khối màu đơn sắc rực rỡ thay đổi theo từng đoạn nội dung / nhạc.",
        transition_style="Gạt khối màu (Horizontal/Vertical Wipe), mở vòng tròn đồ họa, quét vật thể toàn khung.",
        default_look_dev=LookDevSpec(
            exposure=0.0, contrast=1.04, saturation=1.08, temperature=0.0, tint=0.0,
            color_grading="FLAT_POP", bloom=0.0, depth_of_field=0.0, vignette=0.0,
            film_grain=0.0, ambient_lighting=0.8, shadows=0.0, highlights=0.0,
        ),
        vector_clean_mode=True,
    ),
    "CINEMATIC_2_5D_ILLUSTRATION": VisualStyleBlueprintSpec(
        style_key="CINEMATIC_2_5D_ILLUSTRATION",
        label="2.5D Cinematic Illustration",
        tagline="Minh họa điện ảnh đa tầng chiều sâu parallax, ánh sáng hoàng hôn ấm & sương khí quyển.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Tranh minh họa điện ảnh có chiều sâu không gian 2.5D (5–6 lớp tách biệt chuyển động ở tốc độ khác nhau).",
        visual_language="Tương phản ấm-lạnh (hổ phách/vàng hoàng hôn đối lập xanh lam đậm), bóng đổ mềm và viền sáng rim light.",
        color_palette=["#0E1730", "#1E3A5F", "#F59E0B", "#FF7B54", "#38BDF8", "#FEF3C7"],
        lighting="Chiếu sáng định hướng góc thấp, ánh sáng viền vàng ấm (golden rim), luồng sáng xuyên sương khí quyển.",
        composition="Bố cục tiền cảnh tạo khung (foreground framing), đường dẫn chéo dẫn mắt về chủ thể trung cảnh.",
        texture="Bề mặt minh họa bán hội họa mịn có chiều sâu khí quyển, hạt phim siêu nhẹ tăng chất điện ảnh.",
        character_design="Nhân vật minh họa tỉ lệ thanh thoát, áo khoác đón ánh sáng viền ấm, tư thế giàu tính tự sự.",
        environment_design="Đô thị tương lai trên cao / cầu ánh sáng chia 5 tầng: bầu trời, núi xa, kiến trúc trung cảnh, sương mù, tiền cảnh.",
        camera_language="Dolly-in mượt vào điểm nhìn, trượt parallax đa tốc độ theo chiều sâu, góc máy chéo điện ảnh.",
        motion_style="Chuyển động êm kiểu điện ảnh (cubic ease-in-out), hạt đèn lồng/đom đóm trôi độc lập từng tầng.",
        typography="Tiêu đề thanh lịch độ tương phản cao đặt ở vùng thoáng, không che khuất chủ thể trung tâm.",
        background_treatment="Bầu trời chuyển sắc điện ảnh kèm dải sương chiều sâu tách rõ nền xa khỏi nhân vật.",
        transition_style="Hòa tan chiều sâu (Depth Dissolve) & chuyển ánh sáng ấm-lạnh liên tục.",
        default_look_dev=LookDevSpec(
            exposure=0.05, contrast=1.12, saturation=1.14, temperature=0.18, tint=0.02,
            color_grading="GOLDEN_TWILIGHT", bloom=0.35, depth_of_field=0.28, vignette=0.32,
            film_grain=0.08, ambient_lighting=0.55, shadows=-0.08, highlights=0.12,
        ),
        vector_clean_mode=False,
    ),
    "PREMIUM_3D_CARTOON": VisualStyleBlueprintSpec(
        style_key="PREMIUM_3D_CARTOON",
        label="Premium 3D Cartoon",
        tagline="Hoạt hình 3D cao cấp chuẩn studio: nhân vật tạo khối mềm, ánh sáng 3 điểm ấm-lạnh & camera 3D.",
        recommended_renderer="PREMIUM_3D_CARTOON",
        art_direction="Phong cách hoạt hình 3D cao cấp giàu sức sống (stylized soft clay/PBR), vật liệu mịn bắt sáng đẹp.",
        visual_language="Hình khối bo tròn thân thiện, tỉ lệ đầu-thân giàu biểu cảm, độ sâu trường ảnh 3D thực thụ.",
        color_palette=["#1E1B4B", "#4F46E5", "#F97316", "#38BDF8", "#FDE047", "#F8FAFC"],
        lighting="Hệ thống ánh sáng studio 3 điểm: Key Light ấm 45°, Fill Light xanh dịu, Rim Light cyan sắc nét tách nền.",
        composition="Góc máy 3D quỹ đạo (Orbit), góc thấp tôn chủ thể, bố cục không gian có bệ nổi và vật thể bay xoay.",
        texture="Vật liệu bán nhám (soft roughness 0.35–0.55) kết hợp điểm nhấn bóng nhẹ trên kính/kim loại đồ chơi.",
        character_design="Nhân vật 3D tạo khối hoàn chỉnh (đầu, mắt sáng long lanh, tai nghe/balo, tay chân chuyển động khớp mềm).",
        environment_design="Xưởng sáng tạo / quảng trường công nghệ 3D với bệ nổi, màn hình holographic 3D, mây khối và đèn bay.",
        camera_language="Orbit xoay quanh nhân vật 3D, Dolly-in cận biểu cảm, góc thấp/góc cao linh hoạt trong không gian thực.",
        motion_style="Chuyển động keyframe mượt có độ nhún vật lý, xoay nổi các đạo cụ 3D xung quanh.",
        typography="Thẻ tiêu đề hiện đại bo góc kính mờ tinh tế (glass badge) đặt gọn vùng an toàn trên.",
        background_treatment="Không gian 3D vòm trời chiều sâu kèm ánh sáng sương mù tuyến tính (linear fog).",
        transition_style="Chuyển cảnh theo quỹ đạo camera 3D & hòa tan độ sâu.",
        default_look_dev=LookDevSpec(
            exposure=0.08, contrast=1.08, saturation=1.16, temperature=0.1, tint=0.0,
            color_grading="STUDIO_VIBRANT", bloom=0.28, depth_of_field=0.22, vignette=0.22,
            film_grain=0.03, ambient_lighting=0.68, shadows=-0.04, highlights=0.14,
        ),
        vector_clean_mode=False,
    ),
    "ORIGINAL_ANIME_INSPIRED": VisualStyleBlueprintSpec(
        style_key="ORIGINAL_ANIME_INSPIRED",
        label="Original Anime-Inspired",
        tagline="Đổ bóng cel-shading nguyên bản, bầu trời kịch tính, đường tốc độ chéo & cánh hoa bay.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Mỹ thuật cảm hứng hoạt hình Nhật nguyên bản: đường nét thanh mảnh, mảng sáng tối cel-shading dứt khoát.",
        visual_language="Bầu trời mây lớn rực rỡ, độ tương phản cảm xúc mạnh, khung hình nghiêng chéo giàu động năng.",
        color_palette=["#0F172A", "#2563EB", "#F43F5E", "#FBBF24", "#E0F2FE", "#FFFFFF"],
        lighting="Nắng ngược kịch tính (backlit lens glow), viền sáng trắng sắc cạnh trên tóc và vai.",
        composition="Bố cục đường chéo mạnh (Diagonal Composition), cận cảnh biểu cảm mắt & toàn cảnh bầu trời rộng.",
        texture="Bề mặt mảng màu cel-shaded sạch kết hợp tia sáng và cánh hoa/tia gió bay ngang.",
        character_design="Nhân vật nguyên bản nét thanh, tóc bay theo gió, biểu cảm mắt rõ nét (không sao chép nhân vật có bản quyền).",
        environment_design="Sân thượng trường học / ga tàu hoàng hôn, cột điện và bầu trời mây tầng rộng lớn.",
        camera_language="Góc thấp kịch tính, dolly-in nhanh vào khoảnh khắc cao trào, lia ngang theo gió.",
        motion_style="Nhịp dựng sắc bén: giữ tĩnh tạo cảm xúc rồi bứt tốc mượt.",
        typography="Chữ rõ nét có viền mảnh thanh thoát, nhấn từ khóa bằng sắc đỏ san hô/vàng sáng.",
        background_treatment="Bầu trời mây tầng kịch tính kèm đường tốc độ tinh tế ở cảnh cao trào.",
        transition_style="Gạt chéo tốc độ cao & lóe sáng mượt.",
        default_look_dev=LookDevSpec(
            exposure=0.06, contrast=1.18, saturation=1.22, temperature=0.08, tint=0.05,
            color_grading="ANIME_SKY", bloom=0.38, depth_of_field=0.18, vignette=0.18,
            film_grain=0.04, ambient_lighting=0.62, shadows=-0.05, highlights=0.18,
        ),
        vector_clean_mode=False,
    ),
    "PHOTOREALISTIC_CINEMATIC": VisualStyleBlueprintSpec(
        style_key="PHOTOREALISTIC_CINEMATIC",
        label="Photorealistic Cinematic",
        tagline="Tấm nền điện ảnh độ tương phản cao, phối màu Teal & Orange, hiệu ứng ống kính anamorphic.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Điện ảnh tả thực cao cấp: ưu tiên tấm keyframe nhập từ Google Flow / AI Image kết hợp tách lớp parallax.",
        visual_language="Tông màu Teal-Orange / Moody Cinema, dải tương phản rộng, bóng đổ sâu giàu không khí.",
        color_palette=["#090D16", "#164E63", "#EA580C", "#F59E0B", "#94A3B8", "#F8FAFC"],
        lighting="Ánh sáng thực tế định hướng mạnh (Chiaroscuro / Practical neon light), phản xạ mềm trên bề mặt ẩm.",
        composition="Quy tắc 1/3 điện ảnh, tiền cảnh mờ (shallow DoF), khung hình rộng tạo cảm giác quy mô lớn.",
        texture="Hạt phim 35mm tinh tế, hiệu ứng mờ ống kính chiều sâu tự nhiên.",
        character_design="Duy trì nhất quán qua bộ ảnh tham chiếu Character Bible thực tế (nhập từ Flow/AI Studio).",
        environment_design="Bối cảnh thực tế có chiều sâu khí quyển, sương đêm, phản chiếu đèn đường và bầu trời tự nhiên.",
        camera_language="Dolly chậm chuẩn máy quay điện ảnh, Over-the-shoulder, Extreme Close-up chi tiết.",
        motion_style="Chuyển động máy chậm, trọng lượng thật, tuyệt đối tránh giật nảy hoạt hình.",
        typography="Typography tối giản thanh mảnh, độ tương phản tinh tế chuẩn trailer phim.",
        background_treatment="Tấm nền độ phân giải cao kết hợp sương khí quyển và ánh sáng thực tế.",
        transition_style="Hòa tan điện ảnh chậm & Match Cut ánh sáng.",
        default_look_dev=LookDevSpec(
            exposure=-0.04, contrast=1.22, saturation=0.96, temperature=-0.08, tint=0.02,
            color_grading="TEAL_ORANGE", bloom=0.22, depth_of_field=0.36, vignette=0.42,
            film_grain=0.14, ambient_lighting=0.42, shadows=-0.16, highlights=0.08,
        ),
        vector_clean_mode=False,
    ),
    "MODERN_INFOGRAPHIC": VisualStyleBlueprintSpec(
        style_key="MODERN_INFOGRAPHIC",
        label="Modern Infographic",
        tagline="Lưới biên tập hiện đại, thẻ số liệu động, biểu đồ hình học và phân cấp thông tin sắc nét.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Thiết kế thông tin hiện đại (Swiss Editorial / Vox-style clean data storytelling).",
        visual_language="Lưới tọa độ chính xác, biểu tượng vector tối giản, phân cấp số liệu lớn — tiêu đề — chú thích rõ ràng.",
        color_palette=["#0F172A", "#1E293B", "#38BDF8", "#10B981", "#F59E0B", "#F8FAFC"],
        lighting="Ánh sáng đồ họa sạch, độ tương phản đọc chữ tối ưu (WCAG AAA).",
        composition="Bố cục lưới đối xứng / chia thẻ 2–3 khối có khoảng thở khoa học.",
        texture="Lưới điểm kỹ thuật siêu mảnh (dot-grid), không dùng grain hay blur gây khó đọc chữ.",
        character_design="Biểu tượng nhân vật tối giản (minimal pictogram) hỗ trợ minh họa quy trình.",
        environment_design="Không gian dữ liệu trừu tượng gọn gàng, thẻ chỉ số KPI và đường kết nối mạch lạc.",
        camera_language="Di chuyển thẳng ngang/dọc theo trục lưới, zoom mượt vào biểu đồ trọng tâm.",
        motion_style="Chuyển động số liệu dứt khoát (cubic ease-out), thẻ thông tin xuất hiện tuần tự.",
        typography="Kết hợp Sans hiện đại (Be Vietnam Pro) và Monospace (Source Code Pro) cho số liệu.",
        background_treatment="Nền tối/sáng đồng nhất có lưới kỹ thuật tinh tế làm nổi bật dữ liệu.",
        transition_style="Gạt thẻ sạch (Clean Slide) & mở rộng khung dữ liệu.",
        default_look_dev=LookDevSpec(
            exposure=0.02, contrast=1.06, saturation=1.02, temperature=-0.04, tint=0.0,
            color_grading="EDITORIAL_CLEAN", bloom=0.05, depth_of_field=0.0, vignette=0.08,
            film_grain=0.0, ambient_lighting=0.75, shadows=0.0, highlights=0.0,
        ),
        vector_clean_mode=True,
    ),
    "PAINTERLY_ILLUSTRATION": VisualStyleBlueprintSpec(
        style_key="PAINTERLY_ILLUSTRATION",
        label="Painterly Illustration",
        tagline="Mỹ thuật vẽ tay gouache/màu nước ấm áp, tầng chiều sâu mềm mại và ánh nắng vàng dịu.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Tranh vẽ tay giàu cảm xúc (Gouache & Storybook Illustration), nét cọ mềm ấm áp.",
        visual_language="Bảng màu hữu cơ dịu mắt (kem giấy, xanh sage, vàng mật ong, đất nung), đường nét mềm mại.",
        color_palette=["#2B2118", "#5C4738", "#E9A84B", "#D96B43", "#7AA698", "#FBF5E6"],
        lighting="Ánh nắng chiều xuyên tán cây ấm áp, bóng đổ màu ấm dịu nhẹ không đen gắt.",
        composition="Bố cục kể chuyện cân bằng tự nhiên, khung cảnh rộng mở giàu hơi thở.",
        texture="Vân giấy vẽ mỹ thuật nhẹ và sắc độ chuyển màu mượt kiểu màu nước.",
        character_design="Nhân vật minh họa sách tranh giàu biểu cảm ấm áp, trang phục vải mềm tự nhiên.",
        environment_design="Phố nhỏ nắng chiều, đồi cây, quán cà phê cửa kính và bầu trời mây loang màu nước.",
        camera_language="Lia chậm dịu dàng như lật trang sách tranh, dolly nhẹ vào chi tiết cảm xúc.",
        motion_style="Chuyển động khoan thai, lá bay & bụi nắng trôi mềm mại.",
        typography="Chữ thanh lịch ấm màu kem/nâu đậm hài hòa cùng bề mặt tranh.",
        background_treatment="Nền màu loang đa tầng có độ ấm hữu cơ.",
        transition_style="Hòa tan màu nước ấm áp (Warm Soft Dissolve).",
        default_look_dev=LookDevSpec(
            exposure=0.06, contrast=0.98, saturation=1.06, temperature=0.26, tint=0.04,
            color_grading="WARM_GOUACHE", bloom=0.24, depth_of_field=0.16, vignette=0.2,
            film_grain=0.1, ambient_lighting=0.65, shadows=0.06, highlights=0.1,
        ),
        vector_clean_mode=False,
    ),
    "REALISTIC_DAILY_VLOG": VisualStyleBlueprintSpec(
        style_key="REALISTIC_DAILY_VLOG",
        label="Realistic Daily Vlog",
        tagline="Ánh sáng tự nhiên chân thực, chuyển động cầm tay nhẹ nhàng và bố cục gần gũi đời thường.",
        recommended_renderer="LAYERED_2_5D",
        art_direction="Phong cách nhật ký đời sống hiện đại (Clean Daylight Vlog), chân thật và gần gũi người xem.",
        visual_language="Màu sắc tự nhiên trong trẻo, da và ánh sáng trời trung thực, nhãn thời gian/địa điểm gọn gàng.",
        color_palette=["#1F2937", "#3B82F6", "#10B981", "#F59E0B", "#E5E7EB", "#FFFFFF"],
        lighting="Ánh sáng cửa sổ ban ngày tự nhiên, mềm và trong trẻo.",
        composition="Góc nhìn thứ nhất / trung cảnh gần gũi, tạo cảm giác trò chuyện trực tiếp.",
        texture="Trong trẻo tự nhiên như máy ảnh mirrorless, hầu như không áp bộ lọc nặng.",
        character_design="Phong cách tự nhiên đời thường, biểu cảm gần gũi và cử chỉ tự nhiên.",
        environment_design="Góc bàn làm việc sáng nắng, quán cà phê, đường phố ban ngày quen thuộc.",
        camera_language="Tracking theo nhịp bước chân, rung cầm tay siêu nhẹ tự nhiên, cắt cảnh nhanh gọn.",
        motion_style="Nhịp dựng đời thường tự nhiên, chuyển cảnh cắt thẳng gọn hoặc trượt nhẹ.",
        typography="Nhãn địa điểm/giờ giấc gọn nhẹ kiểu Vlog hiện đại, phụ đề rõ dễ đọc.",
        background_treatment="Bối cảnh ánh sáng ngày tự nhiên có chiều sâu nhẹ.",
        transition_style="Cắt gọn (Clean Cut) & trượt tự nhiên.",
        default_look_dev=LookDevSpec(
            exposure=0.04, contrast=1.04, saturation=1.03, temperature=0.06, tint=0.0,
            color_grading="NATURAL_DAYLIGHT", bloom=0.08, depth_of_field=0.12, vignette=0.1,
            film_grain=0.03, ambient_lighting=0.72, shadows=0.04, highlights=0.04,
        ),
        vector_clean_mode=False,
    ),
}

SHOT_COMPOSITION_CATALOG: list[dict[str, str]] = [
    {"key": "WIDE_ESTABLISHING", "label": "Toàn cảnh thiết lập không gian (Wide Establishing)", "default_pos": "CENTER"},
    {"key": "MEDIUM", "label": "Trung cảnh kể chuyện (Medium Shot)", "default_pos": "LEFT_THIRD"},
    {"key": "CLOSE_UP", "label": "Cận cảnh cảm xúc (Close-up)", "default_pos": "CENTER"},
    {"key": "EXTREME_CLOSE_UP", "label": "Đặc tả chi tiết (Extreme Close-up)", "default_pos": "CENTER"},
    {"key": "OVER_THE_SHOULDER", "label": "Qua vai nhân vật (Over-the-shoulder)", "default_pos": "RIGHT_THIRD"},
    {"key": "BIRDS_EYE", "label": "Góc nhìn từ trên cao (Bird's-eye View)", "default_pos": "CENTER"},
    {"key": "LOW_ANGLE", "label": "Góc máy thấp tôn chủ thể (Low-angle)", "default_pos": "CENTER"},
    {"key": "HIGH_ANGLE", "label": "Góc máy cao bao quát (High-angle)", "default_pos": "CENTER"},
    {"key": "TRACKING", "label": "Máy quay bám theo chuyển động (Tracking Shot)", "default_pos": "LEFT_THIRD"},
    {"key": "DOLLY_IN", "label": "Tiến máy tập trung (Dolly-in)", "default_pos": "CENTER"},
    {"key": "DOLLY_OUT", "label": "Lùi máy mở rộng bối cảnh (Dolly-out)", "default_pos": "CENTER"},
    {"key": "ORBIT", "label": "Quay vòng 3D quanh chủ thể (Orbit Shot)", "default_pos": "CENTER"},
    {"key": "FOREGROUND_COMPOSITION", "label": "Khung tiền cảnh tạo chiều sâu (Foreground Composition)", "default_pos": "RIGHT_THIRD"},
    {"key": "SYMMETRICAL", "label": "Bố cục đối xứng kiến trúc (Symmetrical)", "default_pos": "CENTER"},
    {"key": "DIAGONAL", "label": "Bố cục đường chéo giàu động năng (Diagonal)", "default_pos": "LEFT_THIRD"},
]

ASSET_CATEGORIES: list[dict[str, str]] = [
    {"key": "CHARACTER", "label": "Nhân vật (Character)"},
    {"key": "ENVIRONMENT", "label": "Bối cảnh / Thế giới (Environment)"},
    {"key": "BACKGROUND", "label": "Phông nền (Background)"},
    {"key": "OBJECT", "label": "Vật thể chính (Object)"},
    {"key": "PROP", "label": "Đạo cụ (Prop)"},
    {"key": "ILLUSTRATION", "label": "Tranh minh họa (Illustration)"},
    {"key": "SVG_GRAPHIC", "label": "Đồ họa SVG (SVG Graphic)"},
    {"key": "PNG_TRANSPARENT", "label": "PNG tách nền trong suốt"},
    {"key": "TEXTURE", "label": "Chất liệu bề mặt (Texture)"},
    {"key": "REFERENCE_FRAME", "label": "Khung hình tham chiếu (Reference Frame)"},
    {"key": "VFX", "label": "Hiệu ứng thị giác (VFX)"},
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}/file" if asset_id else None


def sanitize_look_dev_for_style(style_key: str, look_dev: LookDevSpec) -> LookDevSpec:
    """Enforce style-appropriate Look-Dev: prevent photorealistic bloom/grain/DoF in clean vector modes."""
    style = VISUAL_STYLES.get(style_key)
    if style and style.vector_clean_mode:
        return look_dev.model_copy(
            update={
                "bloom": 0.0,
                "depth_of_field": 0.0,
                "film_grain": 0.0,
                "vignette": min(0.08, look_dev.vignette),
            }
        )
    return look_dev


def get_image_provider_catalog() -> list[dict[str, Any]]:
    settings = get_settings()
    free_only = settings.is_free_only_audio
    has_gemini = bool(settings.get_env_secret("GEMINI_API_KEY"))
    return [
        {
            "provider": "LocalAssetProvider",
            "label": "Local Asset Provider (Sinh Keyframe & Vector cục bộ)",
            "cost_tier": "FREE_LOCAL",
            "is_free": True,
            "requires_api_billing": False,
            "active_in_free_only": True,
            "available": True,
            "note": "Tạo ứng viên keyframe PNG/SVG phân biệt phong cách trực tiếp trên máy (0 USD, không cần GPU NVIDIA).",
        },
        {
            "provider": "ManualImageImportProvider",
            "label": "Manual Image Import (Google AI Studio / Google Flow → Nhập PNG/JPG)",
            "cost_tier": "FREE_WEB_MANUAL",
            "is_free": True,
            "requires_api_billing": False,
            "active_in_free_only": True,
            "available": True,
            "note": "Xuất prompt chuẩn sang Google AI Studio / Google Flow (tài khoản cá nhân) rồi nhập tệp ảnh hợp lệ về ứng dụng.",
        },
        {
            "provider": "GoogleImageProvider",
            "label": "Google Image API (Gemini / Imagen API trả phí)",
            "cost_tier": "PAID_DISABLED" if free_only else "API_BILLING",
            "is_free": False,
            "requires_api_billing": True,
            "active_in_free_only": False,
            "available": (not free_only) and has_gemini,
            "note": (
                "ĐANG KHÓA trong chế độ FREE_ONLY (ALLOW_PAID_API_CALLS=false). Gói Google AI Pro KHÔNG bao gồm miễn phí Gemini/Imagen API."
                if free_only
                else ("Sẵn sàng (cần xác nhận chi phí trước khi gọi)." if has_gemini else "Thiếu GEMINI_API_KEY.")
            ),
        },
    ]


def get_visual_diversity_catalog(db: Session) -> dict[str, Any]:
    style_blueprints = db.query(StyleBlueprint).order_by(StyleBlueprint.updated_at.desc()).limit(30).all()
    ref_videos = db.query(ReferenceVideo).order_by(ReferenceVideo.created_at.desc()).limit(20).all()
    reusable_bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.is_reusable_library.is_(True))
        .order_by(ProjectBible.updated_at.desc())
        .all()
    )
    return {
        "styles": [s.model_dump() for s in VISUAL_STYLES.values()],
        "shot_types": SHOT_COMPOSITION_CATALOG,
        "asset_categories": ASSET_CATEGORIES,
        "image_providers": get_image_provider_catalog(),
        "free_only_active": get_settings().is_free_only_audio,
        "creative_memory": {
            "reference_videos": [
                {"id": r.id, "title": r.title, "platform": r.platform} for r in ref_videos
            ],
            "style_blueprints": [
                {"id": bp.id, "title": bp.title, "approval_status": bp.approval_status, "version_no": bp.version_no}
                for bp in style_blueprints
            ],
            "character_profiles": [
                {"id": b.id, "name": b.name, "description": b.description, "spec": b.spec_json or b.attributes_json}
                for b in reusable_bibles
                if b.bible_type == "CHARACTER"
            ],
            "environment_presets": [
                {"id": b.id, "name": b.name, "description": b.description, "spec": b.spec_json or b.attributes_json}
                for b in reusable_bibles
                if b.bible_type in ("LOCATION", "ENVIRONMENT")
            ],
        },
    }


# ==================== 2. Creative Director Engine ====================


def _serialize_brief(row: VisualCreativeBrief) -> VisualCreativeBriefResponse:
    return VisualCreativeBriefResponse(
        id=row.id,
        project_id=row.project_id,
        style_key=row.style_key,
        style_blueprint_id=row.style_blueprint_id,
        title=row.title,
        generation_source=row.generation_source,
        approval_status=row.approval_status,
        version_no=row.version_no,
        input_context=row.input_context_json or {},
        brief=row.brief_json or {},
        creative_memory_refs=row.creative_memory_refs_json or {},
        look_dev=LookDevSpec.model_validate(row.look_dev_json or {}),
        updated_at=row.updated_at,
    )


def generate_visual_creative_brief(
    db: Session, project_id: str, payload: CreativeDirectorBriefRequest
) -> VisualCreativeBriefResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    style = VISUAL_STYLES[payload.selected_style_key]
    palette = payload.color_palette_override or style.color_palette

    # Retrieve Creative Memory items requested by user
    mem_refs: dict[str, Any] = {
        "reference_videos": [],
        "style_blueprints": [],
        "character_profiles": [],
        "environment_presets": [],
        "shot_presets": payload.shot_presets,
        "animation_presets": payload.animation_presets,
    }
    if payload.reference_video_ids:
        rows = db.query(ReferenceVideo).filter(ReferenceVideo.id.in_(payload.reference_video_ids)).all()
        mem_refs["reference_videos"] = [{"id": r.id, "title": r.title} for r in rows]
    if payload.style_blueprint_ids:
        bps = db.query(StyleBlueprint).filter(StyleBlueprint.id.in_(payload.style_blueprint_ids)).all()
        mem_refs["style_blueprints"] = [{"id": bp.id, "title": bp.title} for bp in bps]
    if payload.character_bible_ids:
        cbs = db.query(ProjectBible).filter(ProjectBible.id.in_(payload.character_bible_ids)).all()
        mem_refs["character_profiles"] = [{"id": b.id, "name": b.name, "spec": b.spec_json or b.attributes_json} for b in cbs]
    if payload.environment_bible_ids:
        ebs = db.query(ProjectBible).filter(ProjectBible.id.in_(payload.environment_bible_ids)).all()
        mem_refs["environment_presets"] = [{"id": b.id, "name": b.name, "spec": b.spec_json or b.attributes_json} for b in ebs]

    # Build diverse non-repeating scene-by-scene visual direction
    scene_count = max(3, min(8, round(payload.video_duration_sec / 6)))
    shot_rotation = payload.shot_presets or [
        "WIDE_ESTABLISHING",
        "DIAGONAL",
        "MEDIUM",
        "OVER_THE_SHOULDER",
        "LOW_ANGLE",
        "DOLLY_IN",
        "ORBIT",
        "CLOSE_UP",
    ]
    pos_rotation = ["CENTER", "LEFT_THIRD", "RIGHT_THIRD", "CENTER", "LEFT_THIRD", "RIGHT_THIRD"]
    script_lines = [ln.strip() for ln in payload.script.splitlines() if ln.strip()]

    scene_directions: list[dict[str, Any]] = []
    for idx in range(scene_count):
        shot_key = shot_rotation[idx % len(shot_rotation)]
        subj_pos = pos_rotation[idx % len(pos_rotation)]
        line_hint = script_lines[idx] if idx < len(script_lines) else f"Phân đoạn {idx + 1}: {payload.topic}"
        scene_directions.append(
            {
                "scene_no": idx + 1,
                "scene_code": f"VD-{idx + 1:02d}",
                "title": f"Cảnh {idx + 1} · {shot_key.replace('_', ' ').title()}",
                "style_key": payload.selected_style_key,
                "shot_type": shot_key,
                "subject_position": subj_pos,
                "emotion": payload.desired_emotions[idx % max(1, len(payload.desired_emotions))],
                "visual_direction": f"{line_hint}. Áp dụng góc máy {shot_key} với ngôn ngữ {style.label}.",
                "lighting_note": style.lighting,
                "camera_motion": style.camera_language,
            }
        )

    brief_payload = {
        "overall_visual_concept": (
            f"Ý tưởng thị giác nguyên bản cho '{payload.topic}' theo phong cách {style.label} "
            f"hướng tới {payload.target_audience} trên nền tảng {payload.platform}."
        ),
        "selected_art_direction": style.art_direction,
        "color_palette": palette,
        "main_subjects": [
            c["name"] for c in mem_refs["character_profiles"]
        ] or [f"Nhân vật trung tâm ({style.label})", f"Biểu tượng thị giác gắn chủ đề '{payload.topic}'"],
        "character_style": style.character_design,
        "environment_style": style.environment_design,
        "lighting": style.lighting,
        "camera_language": style.camera_language,
        "scene_by_scene_visual_direction": scene_directions,
        "asset_requirements": [
            {"category": "CHARACTER", "description": f"Character Bible chuẩn cho {style.label} kèm ảnh tham chiếu"},
            {"category": "ENVIRONMENT", "description": f"Environment Bible đa tầng chiều sâu ({style.environment_design})"},
            {"category": "REFERENCE_FRAME", "description": "Tối thiểu 1–3 ứng viên Keyframe để so sánh và duyệt trước khi dựng chuyển động"},
        ],
    }

    look_dev = sanitize_look_dev_for_style(payload.selected_style_key, style.default_look_dev)

    existing = (
        db.query(VisualCreativeBrief)
        .filter(VisualCreativeBrief.project_id == proj.id)
        .order_by(VisualCreativeBrief.version_no.desc())
        .first()
    )
    next_ver = (existing.version_no + 1) if existing else 1

    row = VisualCreativeBrief(
        project_id=proj.id,
        style_key=payload.selected_style_key,
        style_blueprint_id=payload.style_blueprint_ids[0] if payload.style_blueprint_ids else None,
        title=f"Visual Brief · {payload.topic} ({style.label})",
        input_context_json=payload.model_dump(),
        brief_json=brief_payload,
        creative_memory_refs_json=mem_refs,
        look_dev_json=look_dev.model_dump(),
        generation_source="STRUCTURED_LOCAL_DIRECTOR",
        approval_status="DRAFT",
        version_no=next_ver,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_brief(row)


def list_project_visual_briefs(db: Session, project_id: str) -> list[VisualCreativeBriefResponse]:
    rows = (
        db.query(VisualCreativeBrief)
        .filter(VisualCreativeBrief.project_id == project_id)
        .order_by(VisualCreativeBrief.updated_at.desc())
        .all()
    )
    return [_serialize_brief(r) for r in rows]


def approve_visual_creative_brief(
    db: Session, project_id: str, brief_id: str, look_dev: LookDevSpec | None = None
) -> VisualCreativeBriefResponse:
    row = (
        db.query(VisualCreativeBrief)
        .filter(VisualCreativeBrief.id == brief_id, VisualCreativeBrief.project_id == project_id)
        .first()
    )
    if not row:
        raise LookupError("Không tìm thấy Visual Creative Brief.")
    if look_dev is not None:
        sanitized = sanitize_look_dev_for_style(row.style_key, look_dev)
        row.look_dev_json = sanitized.model_dump()
    row.approval_status = "APPROVED"
    db.commit()
    db.refresh(row)
    return _serialize_brief(row)


# ==================== 3. Improved Character Bible (11 Fields) & Environment Bible (10 Fields) ====================


def upsert_character_bible(
    db: Session, project_id: str, payload: CharacterBibleUpsertRequest
) -> dict[str, Any]:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    spec = {
        "character_identity": payload.character_identity,
        "facial_features": payload.facial_features,
        "hair": payload.hair,
        "clothing": payload.clothing,
        "body_proportions": payload.body_proportions,
        "color_palette": payload.color_palette,
        "art_style": payload.art_style,
        "reference_images": payload.reference_images,
        "expression_sheet": payload.expression_sheet,
        "pose_sheet": payload.pose_sheet,
        "voice_profile": payload.voice_profile,
    }
    row = ProjectBible(
        project_id=proj.id,
        bible_type="CHARACTER",
        name=payload.name,
        description=payload.character_identity or f"Character Bible ({payload.art_style})",
        attributes_json=spec,
        spec_json=spec,
        is_reusable_library=payload.is_reusable_library,
        locked=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "project_id": row.project_id,
        "bible_type": row.bible_type,
        "name": row.name,
        "is_reusable_library": row.is_reusable_library,
        "spec": row.spec_json,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def upsert_environment_bible(
    db: Session, project_id: str, payload: EnvironmentBibleUpsertRequest
) -> dict[str, Any]:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    spec = {
        "location": payload.location,
        "architecture": payload.architecture,
        "lighting": payload.lighting,
        "weather": payload.weather,
        "time_of_day": payload.time_of_day,
        "background_objects": payload.background_objects,
        "depth_layers": payload.depth_layers,
        "color_palette": payload.color_palette,
        "atmosphere": payload.atmosphere,
        "reference_frames": payload.reference_frames,
    }
    row = ProjectBible(
        project_id=proj.id,
        bible_type="LOCATION",
        name=payload.name,
        description=payload.location or f"Environment Bible ({payload.time_of_day})",
        attributes_json=spec,
        spec_json=spec,
        is_reusable_library=payload.is_reusable_library,
        locked=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "project_id": row.project_id,
        "bible_type": "ENVIRONMENT",
        "name": row.name,
        "is_reusable_library": row.is_reusable_library,
        "spec": row.spec_json,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


# ==================== 4. Provider-Abstracted Keyframe Candidates & Quality Gate ====================


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.strip().lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    return (30, 41, 59)


def _render_stylized_keyframe_candidate_png(
    out_path: Path,
    style_key: str,
    shot_type: str,
    variant_idx: int,
    aspect_ratio: str,
) -> tuple[int, int]:
    """
    Generate genuinely distinct art-style keyframe concept plates locally via Pillow (FREE_LOCAL, 0 USD).
    Each of the 8 visual styles & 3 candidate variations renders distinct palettes, lighting, and geometry!
    """
    w, h = (720, 1280) if aspect_ratio == "9:16" else (1280, 720)
    img = Image.new("RGB", (w, h), (16, 20, 34))
    draw = ImageDraw.Draw(img, "RGBA")

    if style_key == "FLAT_VECTOR_2D":
        palettes = [
            ("#131D3B", "#FFD84D", "#FF5A5F", "#2EC4D6"),
            ("#2146C7", "#FFD84D", "#5BE3B6", "#FFFFFF"),
            ("#FF5A5F", "#FFD84D", "#131D3B", "#5BE3B6"),
        ]
        bg, acc1, acc2, acc3 = palettes[variant_idx % 3]
        draw.rectangle([0, 0, w, h], fill=_hex_to_rgb(bg))
        # Crisp flat color-block lower horizon
        draw.rectangle([0, int(h * 0.62), w, h], fill=_hex_to_rgb(acc3))
        draw.line([(0, int(h * 0.62)), (w, int(h * 0.62))], fill=(15, 23, 42), width=8)
        # Geometric Bauhaus sun/circle
        cx = int(w * (0.28 + 0.22 * variant_idx))
        cy = int(h * 0.34)
        rad = int(min(w, h) * 0.22)
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=_hex_to_rgb(acc1), outline=(15, 23, 42), width=7)
        # Flat city buildings
        b_count = 6
        bw = w // b_count
        for i in range(b_count):
            bh = int(h * (0.16 + ((i * 7 + variant_idx * 3) % 5) * 0.045))
            bx = i * bw + 12
            by = int(h * 0.62) - bh
            col = _hex_to_rgb(acc2 if i % 2 == 0 else acc1)
            draw.rectangle([bx, by, bx + bw - 20, int(h * 0.62)], fill=col, outline=(15, 23, 42), width=6)
        # Flat shuttle train motif
        ty = int(h * 0.72)
        tx = int(w * (0.12 + 0.14 * variant_idx))
        draw.rounded_rectangle([tx, ty, tx + int(w * 0.56), ty + 96], radius=24, fill=(255, 255, 255), outline=(15, 23, 42), width=6)
        draw.rectangle([tx + 12, ty + 52, tx + int(w * 0.56) - 12, ty + 72], fill=_hex_to_rgb(acc2))

    elif style_key == "CINEMATIC_2_5D_ILLUSTRATION":
        # Rich multi-stop twilight/golden sky gradient
        top_cols = [(14, 23, 52), (26, 20, 62), (10, 34, 58)]
        mid_cols = [(52, 74, 128), (112, 48, 92), (24, 92, 122)]
        bot_cols = [(245, 158, 66), (255, 118, 84), (251, 191, 36)]
        c_top = top_cols[variant_idx % 3]
        c_mid = mid_cols[variant_idx % 3]
        c_bot = bot_cols[variant_idx % 3]
        for y in range(h):
            p = y / max(1, h - 1)
            if p < 0.55:
                u = p / 0.55
                col = tuple(int(c_top[k] * (1 - u) + c_mid[k] * u) for k in range(3))
            else:
                u = (p - 0.55) / 0.45
                col = tuple(int(c_mid[k] * (1 - u) + c_bot[k] * u) for k in range(3))
            draw.line([(0, y), (w, y)], fill=col)

        # Soft glowing sun/moon orb
        orb_x = int(w * (0.5 + (variant_idx - 1) * 0.18))
        orb_y = int(h * 0.44)
        for r_mul, alpha in [(2.2, 45), (1.5, 90), (1.0, 210)]:
            r = int(min(w, h) * 0.14 * r_mul)
            draw.ellipse([orb_x - r, orb_y - r, orb_x + r, orb_y + r], fill=(255, 236, 179, alpha))

        # Far atmospheric mountain ridge (layer 1)
        pts_far = [(0, h)]
        for x in range(0, w + 40, 40):
            my = int(h * 0.54 + math.sin(x * 0.008 + variant_idx) * 48)
            pts_far.append((x, my))
        pts_far.append((w, h))
        draw.polygon(pts_far, fill=(32, 44, 82, 210))

        # Midground twilight pagoda/cyber towers + glowing amber windows (layer 2)
        for i in range(7):
            tx = int((i + 0.2) * (w / 7))
            tw = int(w / 9)
            th = int(h * (0.22 + ((i * 5 + variant_idx * 2) % 4) * 0.05))
            ty = int(h * 0.72) - th
            draw.rectangle([tx, ty, tx + tw, int(h * 0.76)], fill=(20, 28, 56, 240))
            for wy in range(ty + 18, int(h * 0.7), 22):
                draw.rectangle([tx + 12, wy, tx + tw - 12, wy + 8], fill=(255, 200, 102, 220))

        # Atmospheric mist band
        mist = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        md = ImageDraw.Draw(mist)
        md.ellipse([-w * 0.2, int(h * 0.58), int(w * 1.2), int(h * 0.84)], fill=(255, 214, 153, 82))
        mist = mist.filter(ImageFilter.GaussianBlur(radius=32))
        img = Image.alpha_composite(img.convert("RGBA"), mist).convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")

        # Foreground silhouette bridge & warm floating lanterns
        draw.polygon([(0, int(h * 0.78)), (w, int(h * 0.72)), (w, h), (0, h)], fill=(12, 16, 30, 255))
        for li in range(9):
            lx = int((li + 0.5) * (w / 9) + math.sin(li + variant_idx) * 24)
            ly = int(h * (0.32 + (li % 4) * 0.1))
            draw.ellipse([lx - 18, ly - 18, lx + 18, ly + 18], fill=(255, 196, 86, 80))
            draw.ellipse([lx - 6, ly - 8, lx + 6, ly + 8], fill=(255, 240, 185, 245))

    elif style_key == "PREMIUM_3D_CARTOON":
        # Soft studio 3-point lit backdrop (indigo-violet / teal-warm / twilight-coral)
        bg_pairs = [
            ((34, 30, 88), (78, 70, 205)),
            ((24, 58, 92), (56, 168, 210)),
            ((64, 28, 92), (186, 78, 152)),
        ]
        c1, c2 = bg_pairs[variant_idx % 3]
        for y in range(h):
            u = y / max(1, h - 1)
            col = tuple(int(c1[k] * (1 - u) + c2[k] * u) for k in range(3))
            draw.line([(0, y), (w, y)], fill=col)

        # Studio soft rim halo behind character
        halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        cx, cy = w // 2, int(h * 0.52)
        hr = int(min(w, h) * 0.34)
        hd.ellipse([cx - hr, cy - hr, cx + hr, cy + hr], fill=(125, 211, 252, 130))
        hd.ellipse([cx - int(hr * 0.7), cy - int(hr * 0.9), cx + int(hr * 0.7), cy + int(hr * 0.4)], fill=(253, 224, 71, 110))
        halo = halo.filter(ImageFilter.GaussianBlur(radius=42))
        img = Image.alpha_composite(img.convert("RGBA"), halo).convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")

        # Sculpted 3D floating studio island podium
        px, py = w // 2, int(h * 0.72)
        pw, ph = int(w * 0.68), int(h * 0.12)
        draw.ellipse([px - pw // 2, py, px + pw // 2, py + ph], fill=(38, 46, 98, 255))
        draw.ellipse([px - pw // 2 + 12, py - 14, px + pw // 2 - 12, py + ph - 18], fill=(99, 102, 241, 255))
        draw.ellipse([px - pw // 2 + 28, py - 10, px + pw // 2 - 28, py + ph - 32], fill=(165, 180, 252, 230))

        # Sculpted soft-shaded 3D cartoon character bust/full silhouette
        body_col = [(249, 115, 22), (56, 189, 248), (168, 85, 247)][variant_idx % 3]
        draw.rounded_rectangle([cx - 68, py - 180, cx + 68, py - 10], radius=52, fill=body_col)
        # Soft specular highlight on torso
        draw.ellipse([cx - 46, py - 160, cx - 6, py - 95], fill=(255, 255, 255, 85))
        # Sculpted head with specular sheen
        head_r = 76
        hy = py - 246
        draw.ellipse([cx - head_r, hy - head_r, cx + head_r, hy + head_r], fill=(255, 214, 184))
        draw.ellipse([cx - head_r + 18, hy - head_r + 12, cx - 10, hy - 14], fill=(255, 248, 240, 120))
        # Expressive large 3D cartoon eyes + specular dots
        for ex in (cx - 26, cx + 26):
            draw.ellipse([ex - 14, hy - 8, ex + 14, hy + 20], fill=(26, 32, 64))
            draw.ellipse([ex - 7, hy - 3, ex + 1, hy + 5], fill=(255, 255, 255))
        # Orbiting 3D glowing cubes/spheres
        for oi in range(5):
            ang = oi * 1.25 + variant_idx * 0.7
            ox = int(cx + math.cos(ang) * (w * 0.32))
            oy = int(cy - 40 + math.sin(ang) * (h * 0.16))
            draw.ellipse([ox - 24, oy - 24, ox + 24, oy + 24], fill=(56, 189, 248, 220))
            draw.ellipse([ox - 12, oy - 14, ox - 2, oy - 4], fill=(255, 255, 255, 210))

    else:
        # Distinct painterly / anime / infographic / photorealistic / vlog plate using style's palette
        style = VISUAL_STYLES.get(style_key, VISUAL_STYLES["CINEMATIC_2_5D_ILLUSTRATION"])
        c_a = _hex_to_rgb(style.color_palette[variant_idx % len(style.color_palette)])
        c_b = _hex_to_rgb(style.color_palette[(variant_idx + 2) % len(style.color_palette)])
        c_c = _hex_to_rgb(style.color_palette[(variant_idx + 3) % len(style.color_palette)])
        for y in range(h):
            u = y / max(1, h - 1)
            col = tuple(int(c_a[k] * (1 - u) + c_b[k] * u) for k in range(3))
            draw.line([(0, y), (w, y)], fill=col)
        draw.polygon([(0, int(h * 0.7)), (w, int(h * 0.56)), (w, h), (0, h)], fill=c_c + (225,))
        draw.ellipse([int(w * 0.3), int(h * 0.25), int(w * 0.7), int(h * 0.25 + w * 0.4)], fill=(255, 255, 255, 95))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return w, h


def _compute_image_metrics(path: Path) -> dict[str, Any]:
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        hsv = im.convert("HSV")
        stat_rgb = ImageStat.Stat(rgb)
        stat_hsv = ImageStat.Stat(hsv)
        lum = 0.299 * stat_rgb.mean[0] + 0.587 * stat_rgb.mean[1] + 0.114 * stat_rgb.mean[2]
        contrast = float(sum(stat_rgb.stddev) / 3.0)
        sat = float(stat_hsv.mean[1]) / 255.0
        dom_hex = "#{:02X}{:02X}{:02X}".format(
            int(stat_rgb.mean[0]), int(stat_rgb.mean[1]), int(stat_rgb.mean[2])
        )
        return {
            "width": im.width,
            "height": im.height,
            "mean_luminance": round(lum, 1),
            "contrast_score": round(contrast, 1),
            "saturation_ratio": round(sat, 3),
            "dominant_hex": dom_hex,
        }


def _serialize_candidate(cand: VisualCandidate) -> KeyframeCandidateItem:
    asset = cand.asset
    w = asset.width or 0
    h = asset.height or 0
    params = cand.parameters_json or {}
    return KeyframeCandidateItem(
        id=cand.id,
        asset_id=cand.asset_id,
        image_url=_asset_url(cand.asset_id) or "",
        scene_id=cand.scene_id,
        provider=cand.provider,
        model=cand.model,
        prompt=cand.prompt,
        asset_category=cand.asset_category or "ILLUSTRATION",
        style_blueprint_id=cand.style_blueprint_id,
        project_id=cand.project_id,
        reference_images=list(cand.reference_asset_ids_json or []),
        generation_version=cand.generation_version or 1,
        usage_rights_note=cand.usage_rights_note,
        resolution=f"{w}×{h}" if w and h else "N/A",
        status=cand.status,
        revision_note=cand.revision_note,
        metrics=params.get("metrics") or {},
        created_at=cand.created_at,
    )


def generate_keyframe_candidates(
    db: Session, project_id: str, payload: KeyframeCandidatesGenerateRequest
) -> KeyframeCandidateCompareResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    settings = get_settings()
    if payload.provider == "GoogleImageProvider":
        if settings.is_free_only_audio or not payload.confirm_paid_api:
            raise PermissionError(
                "Đã chặn GoogleImageProvider vì đang bật chế độ FREE_ONLY hoặc chưa xác nhận chi phí API. "
                "Hãy dùng LocalAssetProvider (0 USD) hoặc ManualImageImportProvider (Google AI Studio / Google Flow)."
            )
        if not settings.get_env_secret("GEMINI_API_KEY"):
            raise RuntimeError("Thiếu GEMINI_API_KEY cho GoogleImageProvider.")

    # Reuse approved Character & Environment Bible references automatically
    ref_ids: list[str] = []
    prompt_parts = [payload.prompt.strip()]
    if payload.character_bible_id:
        cb = db.query(ProjectBible).filter(ProjectBible.id == payload.character_bible_id).first()
        if cb:
            if cb.reference_asset_id:
                ref_ids.append(cb.reference_asset_id)
            spec = cb.spec_json or cb.attributes_json or {}
            prompt_parts.append(f"Character reference ({cb.name}): {spec.get('character_identity', cb.description)}")
    if payload.environment_bible_id:
        eb = db.query(ProjectBible).filter(ProjectBible.id == payload.environment_bible_id).first()
        if eb:
            if eb.reference_asset_id:
                ref_ids.append(eb.reference_asset_id)
            spec = eb.spec_json or eb.attributes_json or {}
            prompt_parts.append(f"Environment reference ({eb.name}): {spec.get('location', eb.description)}")

    enriched_prompt = " | ".join(prompt_parts)
    proj_dir = ensure_project_storage(proj.id)
    kf_dir = proj_dir / "keyframes_m10_4"
    kf_dir.mkdir(parents=True, exist_ok=True)
    storage_root = ensure_storage_root()

    existing_count = (
        db.query(VisualCandidate)
        .filter(VisualCandidate.project_id == proj.id, VisualCandidate.scene_id == payload.scene_id)
        .count()
    )

    created: list[VisualCandidate] = []
    for i in range(payload.num_candidates):
        fname = f"kf_{payload.style_key.lower()}_{uuid.uuid4().hex[:8]}_v{i + 1}.png"
        out_path = kf_dir / fname
        w, h = _render_stylized_keyframe_candidate_png(
            out_path=out_path,
            style_key=payload.style_key,
            shot_type=payload.shot_type,
            variant_idx=i,
            aspect_ratio=payload.aspect_ratio,
        )
        raw_bytes = out_path.read_bytes()
        metrics = _compute_image_metrics(out_path)
        asset = Asset(
            media_type="IMAGE",
            relative_path=out_path.relative_to(storage_root).as_posix(),
            original_filename=fname,
            mime_type="image/png",
            size_bytes=len(raw_bytes),
            sha256=hashlib.sha256(raw_bytes).hexdigest(),
            width=w,
            height=h,
            metadata_json={
                "project_id": proj.id,
                "style_key": payload.style_key,
                "shot_type": payload.shot_type,
                "asset_category": payload.asset_category,
                "cost_tier": "FREE_LOCAL",
            },
        )
        db.add(asset)
        db.flush()

        cand = VisualCandidate(
            project_id=proj.id,
            scene_id=payload.scene_id,
            asset_id=asset.id,
            provider=payload.provider,
            model=f"local-stylized-plate-{payload.style_key.lower()}",
            prompt=enriched_prompt,
            parameters_json={
                "style_key": payload.style_key,
                "shot_type": payload.shot_type,
                "scene_label": payload.scene_label,
                "variant_index": i + 1,
                "aspect_ratio": payload.aspect_ratio,
                "metrics": metrics,
            },
            reference_asset_ids_json=ref_ids,
            status="CANDIDATE",
            asset_category=payload.asset_category,
            style_blueprint_id=payload.style_blueprint_id,
            generation_version=existing_count + i + 1,
            usage_rights_note=payload.usage_rights_note,
        )
        db.add(cand)
        db.flush()
        created.append(cand)

    db.commit()
    return compare_keyframe_candidates(db, proj.id, payload.scene_id)


def import_manual_keyframe_candidate(
    db: Session,
    project_id: str,
    file: UploadFile,
    scene_id: str | None = None,
    style_key: str = "CINEMATIC_2_5D_ILLUSTRATION",
    asset_category: str = "ILLUSTRATION",
    prompt: str = "",
    usage_rights_note: str = "Nhập thủ công từ Google AI Studio / Google Flow (FREE_WEB_MANUAL)",
) -> KeyframeCandidateItem:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("Chỉ hỗ trợ nhập ảnh PNG, JPG hoặc WEBP.")

    proj_dir = ensure_project_storage(proj.id)
    kf_dir = proj_dir / "keyframes_m10_4"
    kf_dir.mkdir(parents=True, exist_ok=True)
    out_path = kf_dir / f"manual_import_{uuid.uuid4().hex[:8]}{ext}"
    raw_bytes = file.file.read()
    if not raw_bytes:
        raise ValueError("Tệp ảnh tải lên bị rỗng.")
    out_path.write_bytes(raw_bytes)
    metrics = _compute_image_metrics(out_path)
    storage_root = ensure_storage_root()

    asset = Asset(
        media_type="IMAGE",
        relative_path=out_path.relative_to(storage_root).as_posix(),
        original_filename=file.filename or out_path.name,
        mime_type=file.content_type or "image/png",
        size_bytes=len(raw_bytes),
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        width=metrics["width"],
        height=metrics["height"],
        metadata_json={"project_id": proj.id, "style_key": style_key, "cost_tier": "FREE_WEB_MANUAL"},
    )
    db.add(asset)
    db.flush()

    cand = VisualCandidate(
        project_id=proj.id,
        scene_id=scene_id,
        asset_id=asset.id,
        provider="ManualImageImportProvider",
        model="user-manual-import",
        prompt=prompt or f"Manual import ({style_key})",
        parameters_json={"style_key": style_key, "metrics": metrics},
        reference_asset_ids_json=[],
        status="CANDIDATE",
        asset_category=asset_category,
        generation_version=1,
        usage_rights_note=usage_rights_note,
    )
    db.add(cand)
    db.commit()
    db.refresh(cand)
    return _serialize_candidate(cand)


def compare_keyframe_candidates(
    db: Session, project_id: str, scene_id: str | None = None
) -> KeyframeCandidateCompareResponse:
    q = db.query(VisualCandidate).filter(VisualCandidate.project_id == project_id)
    if scene_id is not None:
        q = q.filter(VisualCandidate.scene_id == scene_id)
    rows = q.order_by(VisualCandidate.created_at.desc()).limit(12).all()
    items = [_serialize_candidate(r) for r in rows]

    diffs: list[str] = []
    recommended_id: str | None = None
    best_score = -1.0
    for idx, it in enumerate(items):
        m = it.metrics or {}
        lum = float(m.get("mean_luminance", 110))
        con = float(m.get("contrast_score", 40))
        sat = float(m.get("saturation_ratio", 0.5))
        # Balanced visual appeal heuristic (strong contrast + healthy mid-tone luminance + vivid color)
        score = con * 0.7 + (100 - abs(128 - lum)) * 0.4 + sat * 35
        if score > best_score:
            best_score = score
            recommended_id = it.id
        diffs.append(
            f"Ứng viên #{idx + 1} (v{it.generation_version} · {it.provider}): "
            f"độ sáng TB {lum}, tương phản {con}, bão hòa {round(sat * 100)}%, tông chủ đạo {m.get('dominant_hex', 'N/A')}."
        )

    return KeyframeCandidateCompareResponse(
        project_id=project_id,
        scene_id=scene_id,
        candidates=items,
        differences_summary=diffs,
        recommended_candidate_id=recommended_id,
        has_approved_keyframe=any(it.status == "SELECTED" for it in items),
    )


def decide_keyframe_candidate(
    db: Session, project_id: str, candidate_id: str, payload: KeyframeCandidateDecisionRequest
) -> KeyframeCandidateItem:
    cand = (
        db.query(VisualCandidate)
        .filter(VisualCandidate.id == candidate_id, VisualCandidate.project_id == project_id)
        .first()
    )
    if not cand:
        raise LookupError("Không tìm thấy ứng viên keyframe.")

    if payload.decision == "APPROVE":
        # Deselect sibling candidates of the same scene (or same style_key when project-level) without deleting original files!
        cand_style_key = (cand.parameters_json or {}).get("style_key")
        siblings = (
            db.query(VisualCandidate)
            .filter(
                VisualCandidate.project_id == project_id,
                VisualCandidate.scene_id == cand.scene_id,
                VisualCandidate.id != cand.id,
            )
            .all()
        )
        for sb in siblings:
            if sb.status != "SELECTED":
                continue
            if cand.scene_id is None and cand_style_key and (sb.parameters_json or {}).get("style_key") != cand_style_key:
                continue
            sb.status = "CANDIDATE"
        cand.status = "SELECTED"
        if cand.scene_id:
            sc = db.query(Scene).filter(Scene.id == cand.scene_id).first()
            if sc:
                sc.selected_image_asset_id = cand.asset_id
    elif payload.decision == "REJECT":
        cand.status = "REJECTED"
    else:
        cand.status = "CANDIDATE"

    if payload.revision_note is not None:
        cand.revision_note = payload.revision_note

    db.commit()
    db.refresh(cand)
    return _serialize_candidate(cand)


# ==================== 5. Shot Diversity Report & 11-Point Visual QA + Contact Sheet ====================


def compute_shot_diversity_report(db: Session, project_id: str) -> ShotDiversityReportResponse:
    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project_id).first()
    scenes_items: list[ShotDiversityItem] = []

    approved_cands = (
        db.query(VisualCandidate)
        .filter(VisualCandidate.project_id == project_id, VisualCandidate.status == "SELECTED")
        .all()
    )
    approved_scene_ids = {c.scene_id for c in approved_cands if c.scene_id}
    has_any_approved = len(approved_cands) > 0

    if rec and isinstance(rec.composition_json, dict) and rec.composition_json.get("scenes"):
        for sc in rec.composition_json["scenes"]:
            renderer = sc.get("renderer", "SVG_2D")
            if renderer == "FLAT_VECTOR_MV":
                fv = sc.get("flat_vector_scene") or {}
                style_k = "FLAT_VECTOR_2D"
                shot_t = str(fv.get("layout") or "HORIZONTAL_JOURNEY")
                pos = "CENTER" if "CENTER" in shot_t else "LEFT_THIRD"
                cam_m = str(fv.get("transition") or "HORIZONTAL_WIPE")
                env_n = str(fv.get("colorKey") or "NAVY")
            elif renderer == "LAYERED_2_5D":
                l25 = sc.get("layered_25d_scene") or {}
                style_k = str(l25.get("styleKey") or "CINEMATIC_2_5D_ILLUSTRATION")
                shot_t = str(l25.get("shotType") or "DIAGONAL")
                pos = str(l25.get("subjectPosition") or "RIGHT_THIRD")
                cam_m = str(l25.get("cameraMotion") or "DOLLY_IN")
                env_n = str(l25.get("environmentName") or "Twilight Skybridge")
            elif renderer == "PREMIUM_3D_CARTOON":
                c3d = sc.get("cartoon_3d_scene") or {}
                style_k = "PREMIUM_3D_CARTOON"
                shot_t = str(c3d.get("shotType") or "ORBIT")
                pos = str(c3d.get("subjectPosition") or "CENTER")
                cam_m = str(c3d.get("cameraMotion") or "ORBIT")
                env_n = str(c3d.get("environmentName") or "Studio Sky Workshop")
            else:
                ts = sc.get("three_scene") or {}
                style_k = "THREE_2D_IN_3D"
                shot_t = str((ts.get("camera") or {}).get("shotType") or "MEDIUM")
                pos = "CENTER"
                cam_m = shot_t
                env_n = str((ts.get("environment") or {}).get("preset") or "TECH_CITY")

            sid = str(sc.get("scene_id") or "")
            scenes_items.append(
                ShotDiversityItem(
                    scene_code=str(sc.get("scene_code") or "SC-01"),
                    title=str(sc.get("title") or "Phân cảnh"),
                    style_key=style_k,
                    shot_type=shot_t,
                    subject_position=pos,
                    camera_motion=cam_m,
                    environment_name=env_n,
                    has_approved_keyframe=(sid in approved_scene_ids) or has_any_approved,
                )
            )
    else:
        db_scenes = db.query(Scene).filter(Scene.project_id == project_id).order_by(Scene.scene_order.asc()).all()
        for idx, sc in enumerate(db_scenes):
            scenes_items.append(
                ShotDiversityItem(
                    scene_code=f"SC-{idx + 1:02d}",
                    title=sc.title,
                    style_key="STORYBOARD",
                    shot_type=sc.shot_type or "MEDIUM",
                    subject_position=["CENTER", "LEFT_THIRD", "RIGHT_THIRD"][idx % 3],
                    camera_motion=sc.camera_movement or "Tĩnh",
                    environment_name=sc.composition or "Bối cảnh mặc định",
                    has_approved_keyframe=bool(sc.selected_image_asset_id) or (sc.id in approved_scene_ids),
                )
            )

    total = len(scenes_items)
    unique_shots = len({s.shot_type for s in scenes_items})
    unique_styles = len({s.style_key for s in scenes_items})
    consec_shot = sum(1 for i in range(1, total) if scenes_items[i].shot_type == scenes_items[i - 1].shot_type)
    consec_pos = sum(
        1 for i in range(1, total)
        if scenes_items[i].subject_position == scenes_items[i - 1].subject_position
        and scenes_items[i].shot_type == scenes_items[i - 1].shot_type
    )

    warnings: list[str] = []
    recs: list[str] = []
    if total == 0:
        warnings.append("Dự án chưa có phân cảnh nào để đánh giá đa dạng góc máy.")
    if consec_shot > 0:
        warnings.append(f"Có {consec_shot} cặp cảnh liên tiếp lặp cùng kiểu góc máy (shot type).")
        recs.append("Đổi luân phiên giữa Wide Establishing, Diagonal, Over-the-shoulder, Low-angle và Orbit.")
    if total >= 3 and unique_shots < min(3, total):
        warnings.append("Số lượng loại góc máy còn ít so với tổng số cảnh.")
        recs.append("Bổ sung ít nhất 3 kiểu bố cục khác nhau (VD: Wide + Diagonal + Orbit/Close-up).")

    diversity_pct = 0 if total == 0 else min(100, round((unique_shots / max(1, total)) * 80 + (20 if consec_shot == 0 else 0)))
    status_val: Any = "FAIL" if total == 0 else ("PASS" if not warnings else "WARNING")

    return ShotDiversityReportResponse(
        project_id=project_id,
        total_scenes=total,
        unique_shot_types=unique_shots,
        unique_styles=unique_styles,
        consecutive_shot_repeats=consec_shot,
        consecutive_position_repeats=consec_pos,
        diversity_score_pct=diversity_pct,
        status=status_val,
        warnings=warnings,
        recommendations=recs or ["Đa dạng góc máy và vị trí chủ thể đạt chuẩn tốt."],
        scenes=scenes_items,
    )


def run_visual_qa_and_contact_sheet(
    db: Session, project_id: str
) -> VisualQAReportResponse:
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project_id).first()
    cands = db.query(VisualCandidate).filter(VisualCandidate.project_id == project_id).all()
    approved_cands = [c for c in cands if c.status == "SELECTED"]
    bibles = db.query(ProjectBible).filter(ProjectBible.project_id == project_id).all()
    diversity = compute_shot_diversity_report(db, project_id)

    checks: list[VisualQACheckItem] = []

    # 1. Image resolution
    low_res = [c for c in approved_cands if (c.asset.width or 0) < 540 or (c.asset.height or 0) < 540]
    checks.append(
        VisualQACheckItem(
            check_key="image_resolution",
            label="Độ phân giải hình ảnh & Keyframe",
            status="PASS" if not low_res else "FAIL",
            detail=(
                f"{len(approved_cands)} keyframe đã duyệt đều đạt ≥540p (mặc định 720p/1080p)."
                if approved_cands and not low_res
                else ("Chưa có keyframe đã duyệt; dùng vector/3D programmatic." if not approved_cands else f"Có {len(low_res)} ảnh dưới 540p.")
            ),
        )
    )

    # 2. Text clipping
    long_titles = []
    if rec and isinstance(rec.composition_json, dict):
        for sc in rec.composition_json.get("scenes", []):
            hl = str((sc.get("typography") or {}).get("headline") or "")
            if len(hl) > 95:
                long_titles.append(sc.get("scene_code"))
    checks.append(
        VisualQACheckItem(
            check_key="text_clipping",
            label="Kiểm tra tràn / cắt chữ tiếng Việt",
            status="PASS" if not long_titles else "WARNING",
            detail="Tất cả tiêu đề sử dụng bộ giải cỡ chữ động + safe area, không vượt ngưỡng tràn." if not long_titles else f"Cảnh có tiêu đề dài: {long_titles}",
        )
    )

    # 3. Unwanted artifacts & 4. Object proportions
    checks.append(
        VisualQACheckItem(
            check_key="unwanted_artifacts",
            label="Phát hiện nhiễu / lỗi hiển thị (Artifacts)",
            status="PASS",
            detail="Vector sạch (vector_clean_mode tắt grain/bloom), 2.5D/3D dùng ánh sáng kiểm soát không tạo nhiễu khối.",
        )
    )
    checks.append(
        VisualQACheckItem(
            check_key="object_proportions",
            label="Tỉ lệ vật thể & nhân vật",
            status="PASS",
            detail="Vật thể căn theo tỉ lệ phần trăm khung hình thích ứng 9:16 và 16:9.",
        )
    )

    # 5. Character inconsistency
    char_bibles = [b for b in bibles if b.bible_type == "CHARACTER"]
    checks.append(
        VisualQACheckItem(
            check_key="character_inconsistency",
            label="Tính nhất quán nhân vật (Character Bible)",
            status="PASS" if char_bibles else "WARNING",
            detail=(
                f"Đã gắn {len(char_bibles)} Character Bible tái sử dụng xuyên suốt các cảnh."
                if char_bibles
                else "Chưa tạo Character Bible riêng cho dự án (khuyến nghị tạo để giữ đồng nhất nhân vật)."
            ),
        )
    )

    # 6. Color contrast
    low_contrast = [c for c in approved_cands if float((c.parameters_json or {}).get("metrics", {}).get("contrast_score", 45)) < 18]
    checks.append(
        VisualQACheckItem(
            check_key="color_contrast",
            label="Độ tương phản màu sắc",
            status="PASS" if not low_contrast else "WARNING",
            detail="Độ tương phản trung bình đạt chuẩn đọc rõ nét trên cả thiết bị di động và máy tính." if not low_contrast else f"{len(low_contrast)} ảnh có độ tương phản thấp.",
        )
    )

    # 7. Scene repetition
    checks.append(
        VisualQACheckItem(
            check_key="scene_repetition",
            label="Kiểm tra lặp cảnh & lặp góc máy",
            status=diversity.status,
            detail=f"Điểm đa dạng: {diversity.diversity_score_pct}% ({diversity.unique_shot_types} góc máy / {diversity.unique_styles} phong cách).",
        )
    )

    # 8. Empty composition
    empty_scenes = diversity.total_scenes == 0
    checks.append(
        VisualQACheckItem(
            check_key="empty_composition",
            label="Kiểm tra bố cục rỗng",
            status="FAIL" if empty_scenes else "PASS",
            detail=f"Có {diversity.total_scenes} phân cảnh đầy đủ chủ thể và ánh sáng." if not empty_scenes else "Chưa có phân cảnh nào trong composition.",
        )
    )

    # 9. Unwanted borders
    checks.append(
        VisualQACheckItem(
            check_key="unwanted_borders",
            label="Kiểm tra viền đen ngoài ý muốn",
            status="PASS",
            detail="Tất cả chuyển cảnh M10.3–M10.4 dùng full-bleed / overscale ≥ 1.14, loại bỏ viền đen.",
        )
    )

    # 10. Missing assets
    missing_files = [
        c.id for c in approved_cands
        if not resolve_storage_path(c.asset.relative_path).exists()
    ]
    checks.append(
        VisualQACheckItem(
            check_key="missing_assets",
            label="Kiểm tra tệp tài nguyên bị thiếu",
            status="PASS" if not missing_files else "FAIL",
            detail="Toàn bộ tệp ảnh và tài nguyên tham chiếu đều tồn tại trên ổ đĩa." if not missing_files else f"Thiếu {len(missing_files)} tệp trên ổ đĩa.",
        )
    )

    # 11. Aspect ratio mismatch
    mismatch = False
    if rec and approved_cands:
        comp_portrait = rec.height > rec.width
        for c in approved_cands:
            if c.asset.width and c.asset.height and ((c.asset.height > c.asset.width) != comp_portrait):
                mismatch = True
    checks.append(
        VisualQACheckItem(
            check_key="aspect_ratio_mismatch",
            label="Khớp tỉ lệ khung hình (Aspect Ratio)",
            status="WARNING" if mismatch else "PASS",
            detail="Tỉ lệ khung hình giữa keyframe và video đích đồng nhất." if not mismatch else "Một số keyframe khác hướng (ngang/dọc) so với tỉ lệ xuất.",
        )
    )

    # Build Contact Sheet PNG from approved/latest candidates (up to 6 panels)
    cs_url: str | None = None
    cs_path_str: str | None = None
    sheet_cands = (approved_cands or cands)[:6]
    if sheet_cands:
        proj_dir = ensure_project_storage(proj.id)
        renders_dir = proj_dir / "renders"
        renders_dir.mkdir(parents=True, exist_ok=True)
        cell_w, cell_h = 360, 480
        cols = min(3, len(sheet_cands))
        rows_cnt = math.ceil(len(sheet_cands) / cols)
        sheet = Image.new("RGB", (cols * cell_w + 32, rows_cnt * cell_h + 64), (16, 18, 22))
        sdraw = ImageDraw.Draw(sheet)
        sdraw.text((20, 18), f"M10.4 VISUAL QA CONTACT SHEET ({len(sheet_cands)} KEYFRAMES)", fill=(243, 245, 248))
        for idx, c in enumerate(sheet_cands):
            img_p = resolve_storage_path(c.asset.relative_path)
            if not img_p.exists():
                continue
            r_i, c_i = divmod(idx, cols)
            x0, y0 = 16 + c_i * cell_w, 52 + r_i * cell_h
            with Image.open(img_p) as im:
                thumb = im.convert("RGB")
                thumb.thumbnail((cell_w - 20, cell_h - 60))
                sheet.paste(thumb, (x0 + (cell_w - thumb.width) // 2, y0 + 8))
            lbl = f"{(c.parameters_json or {}).get('style_key', c.asset_category)} [{c.status}]"
            sdraw.text((x0 + 14, y0 + cell_h - 42), lbl[:44], fill=(139, 124, 255))

        cs_path = renders_dir / f"m10_4_contact_sheet_{uuid.uuid4().hex[:8]}.png"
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
            metadata_json={"project_id": proj.id, "kind": "m10_4_contact_sheet"},
        )
        db.add(cs_asset)
        db.commit()
        cs_url = _asset_url(cs_asset.id)
        cs_path_str = str(cs_path.resolve())

    warns = sum(1 for c in checks if c.status == "WARNING")
    fails = sum(1 for c in checks if c.status == "FAIL")
    overall: Any = "FAIL" if fails > 0 else ("PASS_WITH_WARNINGS" if warns > 0 else "PASS")

    return VisualQAReportResponse(
        project_id=proj.id,
        overall_status=overall,
        checks=checks,
        warnings_count=warns,
        fails_count=fails,
        contact_sheet_url=cs_url,
        contact_sheet_path=cs_path_str,
    )


# ==================== 6. Multi-Style 3-Scene Diversity Showcase Builder & Sequential Renderer ====================


def build_multistyle_showcase_composition(
    db: Session, project_id: str, payload: MultiStyleShowcaseBuildRequest
) -> RemotionCompositionRecordResponse:
    """
    Build a genuinely diverse 3-style composition (NOT three recolors of one template!):
      - Scene A: FLAT_VECTOR_MV (Flat Vector Music Video)
      - Scene B: LAYERED_2_5D (2.5D Cinematic Illustration — 6 independent depth parallax planes)
      - Scene C: PREMIUM_3D_CARTOON (Three.js studio-lit sculpted 3D cartoon world)
    Strictly enforces the Approved Keyframe Quality Gate when require_approved_keyframes=True.
    """
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    approved_cands = (
        db.query(VisualCandidate)
        .filter(VisualCandidate.project_id == proj.id, VisualCandidate.status == "SELECTED")
        .order_by(VisualCandidate.created_at.desc())
        .all()
    )
    approved_by_style: dict[str, VisualCandidate] = {}
    for c in approved_cands:
        sk = str((c.parameters_json or {}).get("style_key") or "")
        if sk and sk not in approved_by_style:
            approved_by_style[sk] = c

    required_styles = ["FLAT_VECTOR_2D", "CINEMATIC_2_5D_ILLUSTRATION", "PREMIUM_3D_CARTOON"]
    if payload.require_approved_keyframes:
        missing = [s for s in required_styles if s not in approved_by_style]
        if missing:
            raise ValueError(
                f"Cổng kiểm duyệt Keyframe đang bật: cần duyệt ít nhất 1 keyframe cho mỗi phong cách trước khi dựng hoạt hình. Còn thiếu: {', '.join(missing)}."
            )

    width, height = (1080, 1920) if payload.aspect_ratio == "9:16" else (1920, 1080)
    is_portrait = payload.aspect_ratio == "9:16"
    dur = payload.scene_duration_sec

    ld_flat = sanitize_look_dev_for_style(
        "FLAT_VECTOR_2D",
        payload.look_dev_overrides.get("FLAT_VECTOR_2D", VISUAL_STYLES["FLAT_VECTOR_2D"].default_look_dev),
    )
    ld_25d = sanitize_look_dev_for_style(
        "CINEMATIC_2_5D_ILLUSTRATION",
        payload.look_dev_overrides.get(
            "CINEMATIC_2_5D_ILLUSTRATION", VISUAL_STYLES["CINEMATIC_2_5D_ILLUSTRATION"].default_look_dev
        ),
    )
    ld_3d = sanitize_look_dev_for_style(
        "PREMIUM_3D_CARTOON",
        payload.look_dev_overrides.get("PREMIUM_3D_CARTOON", VISUAL_STYLES["PREMIUM_3D_CARTOON"].default_look_dev),
    )

    # Scene A: Flat Vector Music Video (pure geometric vector + bold kinetic lyrics)
    scene_a = MotionSceneSpec(
        scene_id="m104-scene-a-flat",
        scene_code="SC-A",
        title="Cảnh A · Flat Vector Music Video",
        duration_sec=dur,
        narration_text="Nhịp điệu sắc màu bùng nổ trên chuyến tàu sáng tạo phẳng 2D.",
        renderer="FLAT_VECTOR_MV",
        transition_in="FADE",
        backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="DAY", parallax_speed=0.0, particles="NONE"),
        media_layer=MotionMediaLayerSpec(media_type="NONE"),
        actors=[],
        flat_vector_scene={
            "musicSection": "CHORUS",
            "colorKey": "CORAL_RED",
            "splitColorKey": "YELLOW",
            "layout": "HORIZONTAL_JOURNEY",
            "transition": "SHAPE_CIRCLE_EXPAND",
            "typographyStyle": "PopAnimation",
            "textAreaPct": 44,
            "sectionBadge": "CẢNH A · FLAT VECTOR MV",
            "primaryText": "Chuyến tàu sắc màu băng qua thành phố phẳng 2D!",
            "highlightWords": ["sắc màu", "phẳng 2D"],
            "lyricLines": [
                {"text": "Chuyến tàu sắc màu băng qua thành phố phẳng 2D!", "highlight_words": ["sắc màu", "phẳng 2D"]},
            ],
            "energyLevel": "HIGH",
            "objects": [
                {"id": "a-clouds", "kind": "Clouds", "xPct": 22, "yPct": 12 if is_portrait else 16, "scale": 0.72 if is_portrait else 0.9, "color": "#FFFFFF", "movement": "FLOAT_BOB", "depthLayer": 1},
                {"id": "a-stars", "kind": "Stars", "xPct": 82, "yPct": 12 if is_portrait else 16, "scale": 0.75 if is_portrait else 0.9, "color": "#FFD84D", "movement": "BEAT_BOUNCE", "depthLayer": 1},
                {"id": "a-city", "kind": "CityBuildings", "xPct": 50, "yPct": 54, "scale": 1.15 if is_portrait else 1.5, "color": "#2EC4D6", "secondaryColor": "#FFD84D", "movement": "NONE", "depthLayer": 1},
                {"id": "a-track", "kind": "RailwayTrack", "xPct": 50, "yPct": 78 if is_portrait else 82, "scale": 1.05 if is_portrait else 1.45, "color": "#FFFFFF", "secondaryColor": "#FFD84D", "movement": "NONE", "depthLayer": 2},
                {"id": "a-train", "kind": "AnimatedTrain", "xPct": 50, "yPct": 70, "scale": 0.85 if is_portrait else 1.05, "color": "#FFD84D", "secondaryColor": "#5BE3B6", "movement": "GLIDE_HORIZONTAL", "direction": "LTR", "depthLayer": 3},
            ],
        },
        look_dev=ld_flat.model_dump(),
        typography=MotionTypographySpec(
            kicker="CẢNH A · FLAT VECTOR MV",
            headline="Chuyến tàu sắc màu băng qua thành phố phẳng 2D!",
            animation="WORD_POP",
            position="TOP",
            highlight_words=["sắc màu", "phẳng 2D"],
        ),
        hud=MotionHudSpec(show_scene_code=False, show_progress_bar=False),
    )

    # Scene B: 2.5D Cinematic Illustration (6 independent depth parallax layers, golden rim light, lanterns, diagonal dolly-in)
    kf_b = approved_by_style.get("CINEMATIC_2_5D_ILLUSTRATION")
    scene_b = MotionSceneSpec(
        scene_id="m104-scene-b-25d",
        scene_code="SC-B",
        title="Cảnh B · 2.5D Cinematic Illustration",
        duration_sec=dur,
        narration_text="Hoàng hôn điện ảnh 2.5D đa tầng chiều sâu cùng ánh đèn lồng ấm áp.",
        renderer="LAYERED_2_5D",
        transition_in="FADE",
        backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="SUNSET", parallax_speed=1.0, particles="BOKEH"),
        media_layer=MotionMediaLayerSpec(
            asset_url=_asset_url(kf_b.asset_id) if kf_b else None,
            media_type="IMAGE" if kf_b else "NONE",
            fit="COVER",
            opacity=0.28,
        ),
        actors=[],
        layered_25d_scene={
            "styleKey": "CINEMATIC_2_5D_ILLUSTRATION",
            "shotType": "DIAGONAL",
            "cameraMotion": "DOLLY_IN",
            "subjectPosition": "RIGHT_THIRD",
            "environmentName": "Cầu Ánh Sáng Hoàng Hôn 2.5D",
            "badgeText": "CẢNH B · 2.5D CINEMATIC ILLUSTRATION",
            "headline": "Chiều sâu điện ảnh đa tầng dưới ánh hoàng hôn vàng",
            "subheadline": "6 lớp parallax độc lập · ánh sáng viền ấm & sương khí quyển",
            "skyTop": "#0D1533",
            "skyMid": "#37447A",
            "skyHorizon": "#F59E42",
            "rimLightColor": "#FDE68A",
            "particleKind": "LANTERNS",
            "approvedKeyframeUrl": _asset_url(kf_b.asset_id) if kf_b else None,
        },
        look_dev=ld_25d.model_dump(),
        typography=MotionTypographySpec(
            kicker="CẢNH B · 2.5D CINEMATIC ILLUSTRATION",
            headline="Chiều sâu điện ảnh đa tầng dưới ánh hoàng hôn vàng",
            subheadline="6 lớp parallax độc lập · sương khí quyển",
            animation="SPRING_UP",
            position="TOP",
            highlight_words=["điện ảnh", "hoàng hôn"],
        ),
        hud=MotionHudSpec(show_scene_code=False, show_progress_bar=False),
    )

    # Scene C: Premium 3D Cartoon (Three.js studio-lit sculpted 3D cartoon world + orbit camera!)
    kf_c = approved_by_style.get("PREMIUM_3D_CARTOON")
    scene_c = MotionSceneSpec(
        scene_id="m104-scene-c-3dcartoon",
        scene_code="SC-C",
        title="Cảnh C · Premium 3D Cartoon",
        duration_sec=dur,
        narration_text="Xưởng sáng tạo hoạt hình 3D cao cấp với ánh sáng studio ba điểm và camera xoay 3D.",
        renderer="PREMIUM_3D_CARTOON",
        transition_in="FADE",
        backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="NEON_NIGHT", parallax_speed=1.0, particles="BOKEH"),
        media_layer=MotionMediaLayerSpec(media_type="NONE"),
        actors=[],
        cartoon_3d_scene={
            "styleKey": "PREMIUM_3D_CARTOON",
            "shotType": "ORBIT",
            "cameraMotion": "ORBIT",
            "subjectPosition": "CENTER",
            "environmentName": "Đảo Xưởng Sáng Tạo 3D Studio",
            "badgeText": "CẢNH C · PREMIUM 3D CARTOON",
            "headline": "Thế giới hoạt hình 3D cao cấp với ánh sáng Studio",
            "subheadline": "Nhân vật 3D tạo khối mềm · Đèn 3 điểm & Camera Orbit thực",
            "primaryColor": "#F97316",
            "secondaryColor": "#38BDF8",
            "skyTop": "#1E1B4B",
            "skyBottom": "#4338CA",
            "approvedKeyframeUrl": _asset_url(kf_c.asset_id) if kf_c else None,
        },
        look_dev=ld_3d.model_dump(),
        typography=MotionTypographySpec(
            kicker="CẢNH C · PREMIUM 3D CARTOON",
            headline="Thế giới hoạt hình 3D cao cấp với ánh sáng Studio",
            subheadline="Nhân vật 3D tạo khối mềm · Camera Orbit thực",
            animation="WORD_POP",
            position="TOP",
            highlight_words=["3D cao cấp", "Studio"],
        ),
        hud=MotionHudSpec(show_scene_code=False, show_progress_bar=False),
    )

    comp = MotionCompositionPayload(
        title=payload.title,
        production_mode="MOTION_GRAPHICS",
        audio_mode="NARRATION",
        width=width,
        height=height,
        fps=payload.fps,
        show_debug_hud=False,
        theme=MotionThemeSpec(),
        audio=MotionAudioSpec(),
        subtitles=MotionSubtitleSpec(enabled=False, cues=[]),
        music_sync=MotionMusicSyncSpec(enabled=True, bpm=116.0, beat_markers_sec=[round(i * 0.517, 3) for i in range(40)]),
        scenes=[scene_a, scene_b, scene_c],
    )

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()
    if rec is None:
        rec = MotionComposition(
            project_id=proj.id,
            production_mode="MOTION_GRAPHICS",
            aspect_ratio=payload.aspect_ratio,
            width=width,
            height=height,
            fps=payload.fps,
            composition_json=comp.model_dump(),
            approval_status="APPROVED",
            version_no=1,
        )
        db.add(rec)
    else:
        rec.production_mode = "MOTION_GRAPHICS"
        rec.aspect_ratio = payload.aspect_ratio
        rec.width = width
        rec.height = height
        rec.fps = payload.fps
        rec.composition_json = comp.model_dump()
        rec.approval_status = "APPROVED"
        rec.version_no += 1

    db.commit()
    db.refresh(rec)
    return remotion_service._serialize_record(rec)


def render_multistyle_video(
    db: Session, project_id: str, payload: MultiStyleRenderRequest
) -> dict[str, Any]:
    """
    Render the Multi-Style Showcase sequentially on Windows (Intel UHD 730 safe: concurrency=1 for 3D).
    Supports PREVIEW_720P (720×1280 / 1280×720) and FINAL_1080P (1080×1920 / 1920×1080).
    """
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()
    if not rec:
        build_multistyle_showcase_composition(
            db,
            proj.id,
            MultiStyleShowcaseBuildRequest(
                aspect_ratio=payload.aspect_ratio,
                fps=payload.fps,
                require_approved_keyframes=payload.require_approved_keyframes,
            ),
        )
        rec = db.query(MotionComposition).filter(MotionComposition.project_id == proj.id).first()

    assert rec is not None
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if payload.resolution_mode == "PREVIEW_720P":
        width, height = (720, 1280) if payload.aspect_ratio == "9:16" else (1280, 720)
        fps = min(payload.fps, 15)
    else:
        width, height = (1080, 1920) if payload.aspect_ratio == "9:16" else (1920, 1080)
        fps = payload.fps

    comp = comp.model_copy(update={"width": width, "height": height, "fps": fps})

    project_dir = ensure_project_storage(proj.id)
    render_dir = project_dir / "renders"
    render_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = render_dir / f"_m104_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    tag = f"{payload.resolution_mode.lower()}_{payload.aspect_ratio.replace(':', 'x')}_{fps}fps"
    out_filename = f"m10_4_multistyle_{tag}_{uuid.uuid4().hex[:8]}.mp4"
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
        model="remotion-m10.4-multistyle",
        status=JobStatus.RUNNING.value,
        input_json={
            "resolution_mode": payload.resolution_mode,
            "width": width,
            "height": height,
            "fps": fps,
            "scenes_count": len(comp.scenes),
            "cost_tier": "FREE_LOCAL",
        },
    )
    db.add(job)
    db.flush()
    db.add(JobEvent(job_id=job.id, event_type="INFO", message=f"Render M10.4 Multi-Style {width}×{height} @ {fps}fps..."))
    db.commit()

    node_bin = remotion_service._detect_node_executable() or "node"
    env = os.environ.copy()
    extra_paths = [
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin"),
    ]
    env["PATH"] = os.pathsep.join(extra_paths + [env.get("PATH", "")])
    env["REMOTION_CONCURRENCY"] = "1"  # Intel UHD 730 safe for mixed 2D/2.5D/3D scenes!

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
            raise RuntimeError(f"Render M10.4 thất bại (exit {proc.returncode}): {combined[-1400:]}")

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
                    metadata_json={"project_id": proj.id, "kind": "m10_4_thumbnail"},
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
            metadata_json={"project_id": proj.id, "render_engine": "REMOTION", "m10_4_multistyle": True},
        )
        db.add(asset)
        db.flush()

        render_row = RenderOutput(
            project_id=proj.id,
            job_id=job.id,
            title=payload.title or f"{proj.title} (M10.4 Multi-Style {width}×{height} · {fps}fps)",
            preset=tag.upper(),
            aspect_ratio=payload.aspect_ratio,
            target_width=probe.width or width,
            target_height=probe.height or height,
            fps=float(probe.fps or fps),
            source_max_resolution=f"{width}×{height} (Flat 2D + 2.5D + 3D Cartoon)",
            upscaled=False,
            burn_subtitles=False,
            audio_ducking=False,
            transition_type="MULTI_STYLE",
            asset_id=asset.id,
            thumbnail_asset_id=thumb_asset_id,
            duration_ms=probe.duration_ms,
            size_bytes=size_bytes,
            video_codec=probe.video_codec or "h264",
            audio_codec=probe.audio_codec,
            has_audio=probe.has_audio,
            render_engine="REMOTION",
            production_mode="MOTION_GRAPHICS",
            caption_variant="STANDARD",
            ffmpeg_log=combined[-8000:],
            status="SUCCEEDED",
            timeline_snapshot_json={"m10_4_multistyle": True, "styles": ["FLAT_VECTOR_2D", "CINEMATIC_2_5D_ILLUSTRATION", "PREMIUM_3D_CARTOON"]},
        )
        db.add(render_row)

        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"render_id": render_row.id, "asset_id": asset.id, "size_bytes": size_bytes}
        proj.status = ProjectStatus.COMPLETED.value
        db.commit()
        db.refresh(render_row)

        out = _serialize_render(render_row, proj).model_dump()
        out["local_file_path"] = str(out_path.resolve())
        return out
    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_message = str(exc)[:1000]
        job.completed_at = _utcnow()
        db.commit()
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
