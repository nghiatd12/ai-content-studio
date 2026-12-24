from __future__ import annotations

import hashlib
import math
import re
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, get_args

import numpy as np
from fastapi import HTTPException, UploadFile
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import ensure_project_storage, ensure_storage_root
from app.models.creative_asset import CreativeAsset
from app.models.entities import Project
from app.models.reference import Asset
from app.models.storyboard import ProjectBible, Scene
from app.schemas.creative_asset import (
    AssetRoleLiteral,
    CreativeAssetMetadataUpdate,
    CreativeAssetOut,
    CreativeAssetStudioWorkspaceOut,
    ExternalImageProviderInfo,
    FreeBgRemoveRequest,
    GenerateProgrammaticSvgCharacterRequest,
    ImagePromptBuildRequest,
    ImagePromptBuildResponse,
    ImageQACheckItem,
    ImageQAReportOut,
    SvgColorEditRequest,
    SvgExportPngRequest,
)

ALLOWED_ASSET_ROLES: frozenset[str] = frozenset(get_args(AssetRoleLiteral))


def normalize_asset_role(raw: str | None) -> str:
    """Return the canonical asset_role or reject it.

    asset_role is used to build a filename, so only exact allowlisted values
    are accepted (case-insensitive). Anything else, including path fragments
    such as ``../``, ``..\\``, drive letters or separators, is rejected.
    """
    value = (raw or "").strip().upper()
    if value not in ALLOWED_ASSET_ROLES:
        raise HTTPException(
            status_code=400,
            detail=(
                "Vai trò tài sản (asset_role) không hợp lệ. Giá trị cho phép: "
                + ", ".join(sorted(ALLOWED_ASSET_ROLES))
                + "."
            ),
        )
    return value


def resolve_path_inside(base_dir: Path, filename: str, storage_root: Path) -> Path:
    """Join one plain filename to base_dir and prove the result stays inside it.

    Rejects empty names, ``.``/``..``, POSIX or Windows separators, absolute
    paths, drive letters, UNC paths, NUL bytes and anything that resolves
    outside base_dir or storage_root (including via symlinks).
    """
    bad_request = HTTPException(status_code=400, detail="Tên tệp đích không hợp lệ.")
    if not filename or filename in {".", ".."} or "\x00" in filename:
        raise bad_request
    if "/" in filename or "\\" in filename or ":" in filename:
        raise bad_request
    win = PureWindowsPath(filename)
    if PurePosixPath(filename).is_absolute() or win.is_absolute() or win.drive or win.anchor:
        raise bad_request

    base_resolved = base_dir.resolve()
    root_resolved = storage_root.resolve()
    candidate = (base_resolved / filename).resolve()
    if candidate.parent != base_resolved or not candidate.is_relative_to(root_resolved):
        raise bad_request
    return candidate

ORIGIN_BADGES_VI: dict[str, str] = {
    "IMPORTED_AI_IMAGE": "Ảnh AI nhập thủ công (Raster)",
    "PROGRAMMATIC_SVG": "SVG lập trình (Tương thích Inkscape)",
    "INKSCAPE_SVG": "Vector SVG (Inkscape)",
    "KRITA_RASTER": "Ảnh vẽ tay / Krita Raster",
    "USER_UPLOAD": "Tệp người dùng tải lên",
    "LOCAL_ASSET": "Tài nguyên cục bộ",
}

HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def list_external_image_providers() -> list[ExternalImageProviderInfo]:
    """Return strict FREE_ONLY external manual image providers & tool handoffs."""
    return [
        ExternalImageProviderInfo(
            provider_key="google_ai_studio_manual",
            display_name="Google Gemini / Google AI Studio (Thủ công trên Web)",
            provider_category="FREE_WEB_MANUAL",
            website_url="https://aistudio.google.com/",
            creation_method="MANUAL",
            is_free_only_allowed=True,
            supports_svg=False,
            supports_transparency=False,
            download_guidance_vi=(
                "1. Sao chép prompt đã tối ưu -> 2. Mở Google AI Studio hoặc Gemini Web (https://gemini.google.com/) -> "
                "3. Tạo ảnh bằng tài khoản cá nhân (không gọi API trả phí) -> 4. Tải PNG/JPG về máy và kéo-thả vào đây."
            ),
            license_warning_vi=(
                "Không tự động kết luận quyền thương mại. Kiểm tra điều khoản Google Gemini / AI Studio trước khi dùng thương mại."
            ),
            automation_note_vi="Human-in-the-loop hoàn toàn: KHÔNG scraping, KHÔNG browser automation, KHÔNG gọi API trả phí.",
        ),
        ExternalImageProviderInfo(
            provider_key="google_gemini_web_manual",
            display_name="Google Gemini Web / Google AI Pro (Gói cá nhân trên Web)",
            provider_category="SUBSCRIPTION_INCLUDED",
            website_url="https://gemini.google.com/",
            creation_method="MANUAL",
            is_free_only_allowed=True,
            supports_svg=False,
            supports_transparency=False,
            download_guidance_vi=(
                "Dùng quyền lợi gói Google AI Pro trên trình duyệt web cá nhân để tạo ảnh nhân vật/bối cảnh (0 USD phí Gemini API), "
                "tải về máy và kéo-thả nhập vào thư viện."
            ),
            license_warning_vi="Phân biệt rõ gói Google AI Pro (Web) với Gemini API (tính phí riêng). Không tự gắn nhãn thương mại.",
            automation_note_vi="Chỉ mở link thủ công; không tự đăng nhập hoặc vượt giới hạn nhà cung cấp.",
        ),
        ExternalImageProviderInfo(
            provider_key="adobe_firefly_manual",
            display_name="Adobe Firefly (Tạo ảnh thủ công trên Web)",
            provider_category="FREE_WEB_MANUAL",
            website_url="https://firefly.adobe.com/",
            creation_method="MANUAL",
            is_free_only_allowed=True,
            supports_svg=False,
            supports_transparency=True,
            download_guidance_vi=(
                "1. Sao chép prompt -> 2. Mở Adobe Firefly Web bằng gói miễn phí -> 3. Chọn tỉ lệ khung hình phù hợp -> "
                "4. Tải ảnh xuống (có thể có watermark ở gói Free) và kéo-thả vào thư viện để ghi nhận metadata."
            ),
            license_warning_vi=(
                "Gói Adobe Firefly Free có giới hạn điều khoản sử dụng/watermark. Mặc định trạng thái thương mại là UNVERIFIED."
            ),
            automation_note_vi="Không giả định API miễn phí; nhập thủ công an toàn theo đúng điều khoản.",
        ),
        ExternalImageProviderInfo(
            provider_key="inkscape_svg",
            display_name="Inkscape SVG Vector (Cục bộ miễn phí)",
            provider_category="FREE_LOCAL",
            website_url="https://inkscape.org/",
            creation_method="LOCAL",
            is_free_only_allowed=True,
            supports_svg=True,
            supports_transparency=True,
            download_guidance_vi=(
                "Tải file SVG mẫu phân lớp (đầu, thân, tay, chân, phụ kiện), chỉnh sửa trực tiếp bằng Inkscape rồi tải ngược vào Studio."
            ),
            license_warning_vi="Tài nguyên tự vẽ bằng Inkscape (GPLv3 tool) thuộc quyền sáng tạo của bạn; tự xác nhận nếu có nhập tài nguyên ngoài.",
            automation_note_vi="Trao đổi qua tệp SVG cục bộ (file-based handoff), không yêu cầu chạy Inkscape trong backend.",
        ),
        ExternalImageProviderInfo(
            provider_key="krita_raster",
            display_name="Krita Digital Painting (Cục bộ miễn phí)",
            provider_category="FREE_LOCAL",
            website_url="https://krita.org/",
            creation_method="LOCAL",
            is_free_only_allowed=True,
            supports_svg=False,
            supports_transparency=True,
            download_guidance_vi=(
                "Xuất ảnh nền trong suốt PNG/WEBP từ Krita (File -> Export -> PNG với Store Alpha Channel), sau đó kéo-thả vào Character/Environment Studio."
            ),
            license_warning_vi="Tác phẩm tự vẽ trên Krita do người dùng tự quản lý bản quyền; giữ nguyên file gốc `.kra` trên máy để sửa lại.",
            automation_note_vi="File-based handoff sạch qua PNG/WEBP trong suốt, 0 USD, nhẹ RAM.",
        ),
        ExternalImageProviderInfo(
            provider_key="user_upload",
            display_name="Tệp người dùng tải lên (PNG / JPG / WEBP / SVG)",
            provider_category="FREE_LOCAL",
            website_url=None,
            creation_method="LOCAL",
            is_free_only_allowed=True,
            supports_svg=True,
            supports_transparency=True,
            download_guidance_vi="Kéo-thả trực tiếp tệp ảnh hoặc SVG có sẵn trên máy tính vào thư viện dự án.",
            license_warning_vi="Ghi rõ nguồn và giấy phép trong mục License Note; hệ thống không tự tuyên bố quyền thương mại.",
            automation_note_vi="Lưu trữ cục bộ 100%, không truyền dữ liệu ra ngoài.",
        ),
        ExternalImageProviderInfo(
            provider_key="gemini_image_api_paid",
            display_name="Gemini Image API (PAID_DISABLED trong chế độ FREE_ONLY)",
            provider_category="PAID_DISABLED",
            website_url=None,
            creation_method="API",
            is_free_only_allowed=False,
            supports_svg=False,
            supports_transparency=False,
            download_guidance_vi="Đã khóa hoàn toàn khi ALLOW_PAID_API_CALLS=false để tránh phát sinh cước Cloud Billing.",
            license_warning_vi="Bị vô hiệu hóa ở chế độ FREE_ONLY.",
            automation_note_vi="Trả về HTTP 403 PAID_API_BLOCKED_FREE_ONLY nếu bị gọi.",
        ),
    ]


def list_vector_and_raster_tools() -> list[dict[str, Any]]:
    inkscape_bin = shutil.which("inkscape")
    krita_bin = shutil.which("krita")
    return [
        {
            "tool_key": "inkscape",
            "name": "Inkscape (Vector SVG)",
            "official_url": "https://inkscape.org/",
            "installed_locally": bool(inkscape_bin),
            "handoff_mode": "FILE_BASED_SVG_HANDOFF",
            "capabilities": [
                "Nhập / xuất SVG tương thích layer Inkscape (inkscape:label)",
                "Chỉnh sửa màu sắc hình khối trực tiếp trên trình duyệt",
                "Quản lý bộ phận nhân vật, đối tượng và bối cảnh",
                "Xuất PNG nền trong suốt (RGBA)",
            ],
        },
        {
            "tool_key": "krita",
            "name": "Krita (Raster / Digital Painting)",
            "official_url": "https://krita.org/",
            "installed_locally": bool(krita_bin),
            "handoff_mode": "FILE_BASED_PNG_WEBP_HANDOFF",
            "capabilities": [
                "Nhập / xuất ảnh vẽ tay PNG & WEBP giữ nguyên kênh Alpha trong suốt",
                "Hỗ trợ vẽ Character Reference Sheet, Expression & Pose layers",
                "Hỗ trợ tạo biến thể ánh sáng bối cảnh Ngày / Hoàng hôn / Đêm",
            ],
        },
    ]


def _compute_aspect_ratio(width: int | None, height: int | None, fallback: str = "9:16") -> str:
    if not width or not height or width <= 0 or height <= 0:
        return fallback
    g = math.gcd(width, height)
    rw, rh = width // g, height // g
    ratio = width / height
    if abs(ratio - (9 / 16)) < 0.05:
        return "9:16"
    if abs(ratio - (16 / 9)) < 0.05:
        return "16:9"
    if abs(ratio - 1.0) < 0.05:
        return "1:1"
    if abs(ratio - (4 / 5)) < 0.05:
        return "4:5"
    if rw <= 32 and rh <= 32:
        return f"{rw}:{rh}"
    return f"{ratio:.2f}:1"


def _inspect_svg_bytes(raw: bytes) -> tuple[int | None, int | None, bool, dict[str, Any]]:
    text = raw.decode("utf-8", errors="ignore")
    width: int | None = None
    height: int | None = None
    layers: list[dict[str, str]] = []
    colors = sorted({c.upper() for c in HEX_COLOR_RE.findall(text)})[:24]
    try:
        root = ET.fromstring(text)
        w_attr = root.attrib.get("width", "")
        h_attr = root.attrib.get("height", "")
        vb = root.attrib.get("viewBox", "")
        num_re = re.compile(r"([0-9]+(?:\.[0-9]+)?)")
        if w_attr and num_re.search(w_attr):
            width = int(float(num_re.search(w_attr).group(1)))
        if h_attr and num_re.search(h_attr):
            height = int(float(num_re.search(h_attr).group(1)))
        if (not width or not height) and vb:
            parts = [float(p) for p in re.split(r"[\s,]+", vb.strip()) if p]
            if len(parts) == 4:
                width = width or int(round(parts[2]))
                height = height or int(round(parts[3]))
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "g":
                gid = elem.attrib.get("id", "")
                label = (
                    elem.attrib.get("{http://www.inkscape.org/namespaces/inkscape}label")
                    or elem.attrib.get("data-layer")
                    or gid
                )
                if gid or label:
                    layers.append({"id": gid or label, "label": label or gid})
    except ET.ParseError:
        pass
    # SVG supports native vector transparency unless an opaque background rect fills entire viewBox
    return (
        width or 1024,
        height or 1024,
        True,
        {"layers": layers[:40], "colors": colors, "inkscape_compatible": True},
    )


def _inspect_raster_bytes(raw: bytes) -> tuple[int, int, bool]:
    with Image.open(BytesIO(raw)) as img:
        w, h = img.size
        has_alpha = False
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            alpha_extrema = rgba.getchannel("A").getextrema()
            has_alpha = alpha_extrema[0] < 250
        return w, h, has_alpha


def build_image_prompt(db: Session, project_id: str, payload: ImagePromptBuildRequest) -> ImagePromptBuildResponse:
    providers = {p.provider_key: p for p in list_external_image_providers()}
    pinfo = providers.get(payload.provider_key, providers["google_ai_studio_manual"])
    if not pinfo.is_free_only_allowed:
        raise HTTPException(
            status_code=403,
            detail="Provider này bị vô hiệu hóa ở chế độ FREE_ONLY. Vui lòng chọn luồng tạo ảnh thủ công miễn phí hoặc cục bộ.",
        )

    bible_context = ""
    if payload.bible_id:
        bible = db.get(ProjectBible, payload.bible_id)
        if bible and bible.project_id == project_id:
            attrs = bible.attributes_json or {}
            attr_bits = [f"{k}: {v}" for k, v in attrs.items() if v and isinstance(v, (str, int, float))]
            bible_context = f"Character/World consistency reference ({bible.name}): {bible.description}. " + (
                "; ".join(attr_bits[:6]) if attr_bits else ""
            )

    role_directives: dict[str, str] = {
        "CHARACTER": "Full-body clean character design, front 3/4 view, clear silhouette, expressive face, consistent clothing details",
        "CHARACTER_SHEET": "Character turnaround reference sheet showing front view, 3/4 view, side profile, and back view on a clean neutral studio background, identical proportions and outfit",
        "EXPRESSION": f"Character facial expression sheet ({payload.expression_tag or 'happy, explaining, surprised, focused'}), crisp consistent face design, upper-body close-up",
        "POSE": f"Full-body action pose ({payload.pose_tag or 'pointing and explaining'}), clear gesture silhouette, consistent proportions",
        "ENVIRONMENT_BG": f"Clean wide background environment art, {payload.lighting_variant.lower()} lighting, zero characters in foreground, layered depth suitable for 2D/2.5D animation",
        "ENVIRONMENT_MG": f"Midground architectural/nature prop layer, {payload.lighting_variant.lower()} lighting, clean edges for compositing",
        "ENVIRONMENT_FG": f"Foreground framing elements (leaves, rail, desk edge), {payload.lighting_variant.lower()} lighting, isolated on clean solid white/green backdrop for easy cutout",
        "OBJECT": "Isolated educational 2D/stylized object icon, bold clean outlines, centered composition",
        "PROP": "Isolated scene prop asset, crisp silhouette, easy to cut out",
        "ILLUSTRATION": "Original editorial illustration, balanced vertical framing, high readability",
    }

    backdrop = (
        "isolated on a pure flat solid white background (#FFFFFF) with crisp edges for easy transparent cutout, no drop shadow on backdrop"
        if payload.transparent_backdrop_hint
        and payload.asset_role in ("CHARACTER", "CHARACTER_SHEET", "EXPRESSION", "POSE", "OBJECT", "PROP", "ENVIRONMENT_FG")
        else f"rich atmospheric {payload.lighting_variant.lower()} lighting with clear visual focal hierarchy"
    )

    parts = [
        f"{role_directives.get(payload.asset_role, role_directives['ILLUSTRATION'])}.",
        f"Subject: {payload.subject_name}.",
        f"Details: {payload.description}." if payload.description.strip() else "",
        bible_context,
        f"Art Style: {payload.art_style}.",
        f"Composition & Backdrop: {backdrop}.",
        f"Aspect ratio {payload.aspect_ratio}, high resolution, clean sharp lines, original artwork, no watermarks, no embedded text.",
    ]
    prompt_en = " ".join(p.strip() for p in parts if p and p.strip())
    prompt_vi_summary = (
        f"Prompt chuẩn hóa cho vai trò {payload.asset_role} · Chủ thể '{payload.subject_name}' · "
        f"Phong cách '{payload.art_style}' · Ánh sáng {payload.lighting_variant} · Khung hình {payload.aspect_ratio}."
    )

    return ImagePromptBuildResponse(
        provider_key=pinfo.provider_key,
        provider_display_name=pinfo.display_name,
        provider_category=pinfo.provider_category,
        website_url=pinfo.website_url,
        prompt_en=prompt_en,
        prompt_vi_summary=prompt_vi_summary,
        negative_prompt_hint="blurry, watermark, signature, distorted anatomy, extra fingers, text overlay, copyrighted logo",
        recommended_aspect_ratio=payload.aspect_ratio,
        download_guidance_vi=pinfo.download_guidance_vi,
        license_warning_vi=pinfo.license_warning_vi,
    )


def run_image_qa(db: Session, item: CreativeAsset) -> ImageQAReportOut:
    """6-point Image QA returning warnings for human review & final approval."""
    checks: list[ImageQACheckItem] = []
    storage_root = ensure_storage_root()
    asset = item.asset or db.get(Asset, item.asset_id)
    file_path = (storage_root / asset.relative_path) if asset else None

    # 1. Missing asset check
    file_ok = bool(file_path and file_path.exists() and file_path.stat().st_size > 0)
    checks.append(
        ImageQACheckItem(
            check_key="missing_asset",
            label_vi="Tính toàn vẹn tệp tài nguyên (Missing Asset)",
            status="PASS" if file_ok else "FAIL",
            detail_vi=(
                f"Tệp tồn tại hợp lệ ({asset.size_bytes:,} bytes)."
                if file_ok and asset
                else "Không tìm thấy tệp thực tế trên ổ đĩa cục bộ!"
            ),
        )
    )

    # 2. Resolution check
    w, h = item.width or 0, item.height or 0
    if w >= 720 and h >= 720:
        res_status, res_detail = "PASS", f"Độ phân giải đạt chuẩn sản xuất ({w}×{h})."
    elif w >= 480 and h >= 480:
        res_status, res_detail = "WARN", f"Độ phân giải trung bình ({w}×{h}); khuyến nghị ≥ 1024px cho xuất 1080×1920."
    else:
        res_status, res_detail = "FAIL", f"Độ phân giải quá thấp ({w}×{h}), dễ vỡ nét khi dựng video."
    checks.append(ImageQACheckItem(check_key="resolution", label_vi="Độ phân giải (Resolution)", status=res_status, detail_vi=res_detail))

    # 3. Aspect ratio check
    detected_ar = _compute_aspect_ratio(w, h, fallback=item.aspect_ratio)
    ar_match = detected_ar == item.aspect_ratio or item.asset_role in ("CHARACTER", "OBJECT", "PROP", "EXPRESSION", "POSE")
    checks.append(
        ImageQACheckItem(
            check_key="aspect_ratio",
            label_vi="Tỉ lệ khung hình (Aspect Ratio)",
            status="PASS" if ar_match else "WARN",
            detail_vi=(
                f"Khớp tỉ lệ {detected_ar} (mục tiêu {item.aspect_ratio})."
                if ar_match
                else f"Tỉ lệ đo thực tế là {detected_ar}, khác mục tiêu {item.aspect_ratio}."
            ),
        )
    )

    # 4. Transparency check
    needs_alpha = item.asset_role in ("CHARACTER", "EXPRESSION", "POSE", "OBJECT", "PROP", "ENVIRONMENT_FG")
    if not needs_alpha:
        tr_status, tr_detail = "PASS", "Bối cảnh/minh họa nền không bắt buộc kênh trong suốt."
    elif item.has_transparency:
        tr_status, tr_detail = "PASS", "Có kênh trong suốt Alpha / Vector SVG sạch — ghép trực tiếp vào cảnh."
    else:
        tr_status, tr_detail = (
            "WARN",
            "Tài nguyên nhân vật/đối tượng chưa có nền trong suốt. Có thể dùng công cụ Tách nền cục bộ (miễn phí) hoặc Krita/Inkscape.",
        )
    checks.append(ImageQACheckItem(check_key="transparency", label_vi="Kênh trong suốt (Transparency)", status=tr_status, detail_vi=tr_detail))

    # 5. Character consistency linkage check
    is_char_role = item.asset_role in ("CHARACTER", "CHARACTER_SHEET", "EXPRESSION", "POSE")
    if not is_char_role:
        cc_status, cc_detail = "PASS", "Không thuộc nhóm nhân vật — không yêu cầu Character Bible."
    elif item.bible_id:
        cc_status, cc_detail = (
            "PASS",
            f"Đã gắn với Character Bible ({item.bible_id[:8]}…) · Nguồn: {ORIGIN_BADGES_VI.get(item.asset_origin, item.asset_origin)}.",
        )
    else:
        cc_status, cc_detail = "WARN", "Chưa liên kết với Character Bible cụ thể để tái sử dụng nhất quán giữa các cảnh."
    checks.append(
        ImageQACheckItem(
            check_key="character_consistency",
            label_vi="Tính nhất quán nhân vật (Character Consistency)",
            status=cc_status,
            detail_vi=cc_detail,
        )
    )

    # 6. License & Human Quality Review Gate
    if item.approval_status == "APPROVED":
        rev_status = "PASS"
        rev_detail = f"Người dùng đã duyệt tài nguyên · Quyền thương mại: {item.commercial_usage_status}."
    elif item.approval_status == "REJECTED":
        rev_status = "FAIL"
        rev_detail = "Tài nguyên đã bị từ chối bởi người dùng."
    else:
        rev_status = "WARN"
        rev_detail = (
            f"Đang chờ người dùng xem và duyệt thủ công (Commercial: {item.commercial_usage_status} — không tự động xác nhận thương mại)."
        )
    checks.append(
        ImageQACheckItem(
            check_key="quality_review",
            label_vi="Duyệt chất lượng & Quyền sử dụng (User Review)",
            status=rev_status,
            detail_vi=rev_detail,
        )
    )

    overall: str = "PASS"
    if any(c.status == "FAIL" for c in checks):
        overall = "FAIL"
    elif any(c.status == "WARN" for c in checks):
        overall = "WARN"

    return ImageQAReportOut(overall_status=overall, checks=checks, user_approval_required=True)


def _to_out(item: CreativeAsset) -> CreativeAssetOut:
    asset = item.asset
    return CreativeAssetOut(
        id=item.id,
        project_id=item.project_id,
        asset_id=item.asset_id,
        bible_id=item.bible_id,
        scene_id=item.scene_id,
        title=item.title,
        asset_role=item.asset_role,
        asset_origin=item.asset_origin,
        origin_badge_vi=ORIGIN_BADGES_VI.get(item.asset_origin, item.asset_origin),
        provider=item.provider,
        provider_category=item.provider_category,
        model=item.model,
        source_url=item.source_url,
        original_prompt=item.original_prompt,
        reference_asset_ids=list(item.reference_asset_ids_json or []),
        creation_method=item.creation_method,
        license_note=item.license_note,
        commercial_usage_status=item.commercial_usage_status,
        aspect_ratio=item.aspect_ratio,
        width=item.width,
        height=item.height,
        has_transparency=bool(item.has_transparency),
        expression_tag=item.expression_tag,
        pose_tag=item.pose_tag,
        lighting_variant=item.lighting_variant,
        svg_layers=dict(item.svg_layers_json or {}),
        version_no=item.version_no,
        approval_status=item.approval_status,
        qa_report=dict(item.qa_report_json or {}),
        mime_type=asset.mime_type if asset else "application/octet-stream",
        size_bytes=asset.size_bytes if asset else 0,
        asset_url=f"/api/v1/assets/{item.asset_id}",
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _ensure_project(db: Session, project_id: str) -> Project:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    return proj


def _store_bytes_as_creative_asset(
    db: Session,
    *,
    project_id: str,
    raw: bytes,
    filename: str,
    mime_type: str,
    title: str,
    asset_role: str,
    asset_origin: str,
    provider: str,
    provider_category: str,
    creation_method: str,
    model: str | None = None,
    source_url: str | None = None,
    original_prompt: str = "",
    reference_asset_ids: list[str] | None = None,
    license_note: str | None = None,
    commercial_usage_status: str = "UNVERIFIED",
    target_aspect_ratio: str | None = None,
    bible_id: str | None = None,
    scene_id: str | None = None,
    expression_tag: str | None = None,
    pose_tag: str | None = None,
    lighting_variant: str = "NEUTRAL",
    version_no: int = 1,
) -> CreativeAsset:
    _ensure_project(db, project_id)
    asset_role = normalize_asset_role(asset_role)
    ext = Path(filename).suffix.lower() or ".png"
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(status_code=400, detail=f"Định dạng không hỗ trợ ({ext}). Chỉ hỗ trợ PNG, JPG, WEBP, SVG.")

    is_svg = ext == ".svg" or "svg" in mime_type.lower()
    if is_svg:
        width, height, has_transparency, svg_layers = _inspect_svg_bytes(raw)
        final_mime = "image/svg+xml"
    else:
        try:
            width, height, has_transparency = _inspect_raster_bytes(raw)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Tệp ảnh không hợp lệ hoặc bị hỏng: {exc}") from exc
        svg_layers = {}
        final_mime = mime_type or (f"image/{ext.lstrip('.')}")

    storage_root = ensure_storage_root().resolve()
    dest_dir = ensure_project_storage(project_id) / "images" / "creative_assets"
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{asset_role.lower()}_{uuid.uuid4().hex[:10]}{ext}"
    dest_path = resolve_path_inside(dest_dir, safe_name, storage_root)
    dest_path.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()

    db_asset = Asset(
        media_type="IMAGE",
        relative_path=dest_path.resolve().relative_to(storage_root).as_posix(),
        original_filename=filename,
        mime_type=final_mime,
        size_bytes=len(raw),
        sha256=sha,
        width=width,
        height=height,
        metadata_json={
            "creative_asset_role": asset_role,
            "asset_origin": asset_origin,
            "provider": provider,
            "has_transparency": has_transparency,
        },
    )
    db.add(db_asset)
    db.flush()

    aspect_ratio = target_aspect_ratio or _compute_aspect_ratio(width, height)
    # Enforce honest non-auto commercial status
    safe_commercial = commercial_usage_status if commercial_usage_status in {
        "UNVERIFIED", "PERSONAL_ONLY", "ALLOWED_WITH_ATTRIBUTION", "COMMERCIAL_VERIFIED"
    } else "UNVERIFIED"

    item = CreativeAsset(
        project_id=project_id,
        asset_id=db_asset.id,
        bible_id=bible_id or None,
        scene_id=scene_id or None,
        title=(title or Path(filename).stem).strip()[:255],
        asset_role=asset_role,
        asset_origin=asset_origin,
        provider=provider,
        provider_category=provider_category,
        model=model or None,
        source_url=source_url or None,
        original_prompt=original_prompt or "",
        reference_asset_ids_json=list(reference_asset_ids or []),
        creation_method=creation_method,
        license_note=(
            license_note.strip()
            if license_note and license_note.strip()
            else "Chưa xác minh quyền thương mại — người dùng cần kiểm tra điều khoản công cụ tạo ảnh gốc."
        ),
        commercial_usage_status=safe_commercial,
        aspect_ratio=aspect_ratio,
        width=width,
        height=height,
        has_transparency=has_transparency,
        expression_tag=expression_tag or None,
        pose_tag=pose_tag or None,
        lighting_variant=lighting_variant or "NEUTRAL",
        svg_layers_json=svg_layers,
        version_no=version_no,
        approval_status="DRAFT",
        qa_report_json={},
    )
    item.asset = db_asset
    db.add(item)
    db.flush()

    qa = run_image_qa(db, item)
    item.qa_report_json = qa.model_dump()
    db.commit()
    db.refresh(item)
    return item


async def import_uploaded_creative_asset(
    db: Session,
    *,
    project_id: str,
    file: UploadFile,
    title: str,
    asset_role: str,
    asset_origin: str,
    provider: str,
    model: str | None,
    source_url: str | None,
    original_prompt: str,
    license_note: str | None,
    commercial_usage_status: str,
    aspect_ratio: str | None,
    bible_id: str | None,
    scene_id: str | None,
    expression_tag: str | None,
    pose_tag: str | None,
    lighting_variant: str,
) -> CreativeAssetOut:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Tệp tải lên rỗng.")
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Kích thước ảnh vượt quá giới hạn 25 MB.")

    providers = {p.provider_key: p for p in list_external_image_providers()}
    pinfo = providers.get(provider)
    provider_cat = pinfo.provider_category if pinfo else "FREE_LOCAL"
    creation_method = pinfo.creation_method if pinfo else "MANUAL"
    if provider_cat == "PAID_DISABLED":
        raise HTTPException(status_code=403, detail="Không cho phép gắn nguồn PAID_DISABLED ở chế độ FREE_ONLY.")

    item = _store_bytes_as_creative_asset(
        db,
        project_id=project_id,
        raw=raw,
        filename=file.filename or "imported_asset.png",
        mime_type=file.content_type or "image/png",
        title=title,
        asset_role=asset_role,
        asset_origin=asset_origin,
        provider=provider,
        provider_category=provider_cat,
        creation_method=creation_method,
        model=model,
        source_url=source_url,
        original_prompt=original_prompt,
        license_note=license_note,
        commercial_usage_status=commercial_usage_status,
        target_aspect_ratio=aspect_ratio,
        bible_id=bible_id,
        scene_id=scene_id,
        expression_tag=expression_tag,
        pose_tag=pose_tag,
        lighting_variant=lighting_variant,
    )
    return _to_out(item)


def create_programmatic_svg_character(
    db: Session,
    project_id: str,
    payload: GenerateProgrammaticSvgCharacterRequest,
) -> CreativeAssetOut:
    """Create a clean, Inkscape-compatible multi-layer SVG character with editable body parts."""
    mouth_svg = (
        '<path d="M 232 192 Q 256 212 280 192" fill="none" stroke="#1D1E26" stroke-width="6" stroke-linecap="round"/>'
        if payload.expression_tag.upper() != "SURPRISED"
        else '<ellipse cx="256" cy="196" rx="12" ry="15" fill="#1D1E26"/>'
    )
    right_arm_svg = (
        f'<line x1="304" y1="274" x2="386" y2="232" stroke="{payload.shirt_color}" stroke-width="26" stroke-linecap="round"/>'
        f'<line x1="304" y1="274" x2="386" y2="232" stroke="#1D1E26" stroke-width="6" stroke-linecap="round" opacity="0.25"/>'
        f'<circle cx="390" cy="230" r="16" fill="{payload.skin_color}" stroke="#1D1E26" stroke-width="6"/>'
        if payload.pose_tag.upper() in ("POINTING", "EXPLAINING")
        else f'<line x1="304" y1="274" x2="348" y2="356" stroke="{payload.shirt_color}" stroke-width="26" stroke-linecap="round"/>'
        f'<circle cx="350" cy="360" r="16" fill="{payload.skin_color}" stroke="#1D1E26" stroke-width="6"/>'
    )

    svg_doc = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
     width="512" height="512" viewBox="0 0 512 512">
  <g id="layer_legs" inkscape:groupmode="layer" inkscape:label="Legs">
    <rect x="210" y="368" width="34" height="96" rx="14" fill="{payload.pants_color}" stroke="#1D1E26" stroke-width="6"/>
    <rect x="268" y="368" width="34" height="96" rx="14" fill="{payload.pants_color}" stroke="#1D1E26" stroke-width="6"/>
    <ellipse cx="222" cy="468" rx="28" ry="14" fill="#1E293B" stroke="#1D1E26" stroke-width="5"/>
    <ellipse cx="288" cy="468" rx="28" ry="14" fill="#1E293B" stroke="#1D1E26" stroke-width="5"/>
  </g>
  <g id="layer_torso" inkscape:groupmode="layer" inkscape:label="Torso">
    <rect x="196" y="246" width="120" height="132" rx="34" fill="{payload.shirt_color}" stroke="#1D1E26" stroke-width="6"/>
  </g>
  <g id="layer_arms" inkscape:groupmode="layer" inkscape:label="Arms">
    <line x1="208" y1="274" x2="158" y2="352" stroke="{payload.shirt_color}" stroke-width="26" stroke-linecap="round"/>
    <circle cx="156" cy="356" r="16" fill="{payload.skin_color}" stroke="#1D1E26" stroke-width="6"/>
    {right_arm_svg}
  </g>
  <g id="layer_head" inkscape:groupmode="layer" inkscape:label="Head">
    <circle cx="256" cy="174" r="64" fill="{payload.skin_color}" stroke="#1D1E26" stroke-width="6"/>
  </g>
  <g id="layer_expression" inkscape:groupmode="layer" inkscape:label="Expression">
    <circle cx="234" cy="166" r="7" fill="#1D1E26"/>
    <circle cx="278" cy="166" r="7" fill="#1D1E26"/>
    {mouth_svg}
  </g>
  <g id="layer_hat" inkscape:groupmode="layer" inkscape:label="Hat">
    <path d="M 192 138 Q 256 74 320 138 Z" fill="{payload.hat_color}" stroke="#1D1E26" stroke-width="6"/>
    <rect x="172" y="132" width="168" height="18" rx="9" fill="{payload.hat_color}" stroke="#1D1E26" stroke-width="6"/>
  </g>
</svg>
"""
    item = _store_bytes_as_creative_asset(
        db,
        project_id=project_id,
        raw=svg_doc.encode("utf-8"),
        filename=f"character_{payload.pose_tag.lower()}.svg",
        mime_type="image/svg+xml",
        title=payload.title,
        asset_role="CHARACTER",
        asset_origin="PROGRAMMATIC_SVG",
        provider="inkscape_svg",
        provider_category="FREE_LOCAL",
        creation_method="LOCAL",
        original_prompt=f"Programmatic Inkscape-compatible SVG character ({payload.pose_tag} / {payload.expression_tag})",
        license_note="SVG lập trình tạo cục bộ bởi AI Content Studio (tương thích mở & chỉnh sửa trong Inkscape).",
        commercial_usage_status="COMMERCIAL_VERIFIED",
        target_aspect_ratio="1:1",
        bible_id=payload.bible_id,
        expression_tag=payload.expression_tag,
        pose_tag=payload.pose_tag,
        lighting_variant="NEUTRAL",
    )
    return _to_out(item)


def edit_svg_asset_colors(
    db: Session,
    creative_asset_id: str,
    payload: SvgColorEditRequest,
) -> CreativeAssetOut:
    item = db.get(CreativeAsset, creative_asset_id)
    if not item or not item.asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên.")
    if "svg" not in (item.asset.mime_type or "").lower():
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ chỉnh màu trực tiếp trên tệp SVG.")

    storage_root = ensure_storage_root()
    src_path = storage_root / item.asset.relative_path
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Tệp SVG gốc không tồn tại trên ổ đĩa.")

    svg_text = src_path.read_text(encoding="utf-8")
    for old_hex, new_hex in payload.color_replacements.items():
        if HEX_COLOR_RE.fullmatch(old_hex.strip()) and HEX_COLOR_RE.fullmatch(new_hex.strip()):
            svg_text = re.sub(re.escape(old_hex.strip()), new_hex.strip(), svg_text, flags=re.IGNORECASE)

    new_item = _store_bytes_as_creative_asset(
        db,
        project_id=item.project_id,
        raw=svg_text.encode("utf-8"),
        filename=f"{Path(item.asset.original_filename or 'vector').stem}_v{item.version_no + 1}.svg",
        mime_type="image/svg+xml",
        title=payload.new_title or f"{item.title} (v{item.version_no + 1})",
        asset_role=item.asset_role,
        asset_origin="INKSCAPE_SVG" if item.asset_origin == "INKSCAPE_SVG" else "PROGRAMMATIC_SVG",
        provider=item.provider,
        provider_category=item.provider_category,
        creation_method="LOCAL",
        original_prompt=item.original_prompt,
        reference_asset_ids=list(set((item.reference_asset_ids_json or []) + [item.asset_id])),
        license_note=item.license_note,
        commercial_usage_status=item.commercial_usage_status,
        target_aspect_ratio=item.aspect_ratio,
        bible_id=item.bible_id,
        scene_id=item.scene_id,
        expression_tag=item.expression_tag,
        pose_tag=item.pose_tag,
        lighting_variant=item.lighting_variant,
        version_no=item.version_no + 1,
    )
    return _to_out(new_item)


def _rasterize_svg_to_transparent_png_bytes(svg_path: Path, width: int, height: int) -> bytes:
    """Rasterize SVG to a true RGBA transparent PNG using Inkscape CLI if installed,
    or pure-Python XML shape renderer fallback (zero heavy dependencies, 100% transparent RGBA)."""
    inkscape = shutil.which("inkscape")
    if inkscape:
        out_tmp = svg_path.with_suffix(".export_tmp.png")
        try:
            proc = subprocess.run(
                [inkscape, str(svg_path), "--export-type=png", f"--export-filename={out_tmp}", f"-w={width}", f"-h={height}"],
                capture_output=True,
                timeout=30,
                check=False,
            )
            if proc.returncode == 0 and out_tmp.exists():
                data = out_tmp.read_bytes()
                out_tmp.unlink(missing_ok=True)
                return data
        finally:
            out_tmp.unlink(missing_ok=True)

    # Pure-Python clean transparent RGBA renderer for basic SVG shapes (rect, circle, ellipse, line, polygon)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    text = svg_path.read_text(encoding="utf-8", errors="ignore")
    try:
        root = ET.fromstring(text)
        vb = root.attrib.get("viewBox", "0 0 512 512")
        parts = [float(p) for p in re.split(r"[\s,]+", vb.strip()) if p]
        vw = parts[2] if len(parts) == 4 and parts[2] > 0 else 512.0
        vh = parts[3] if len(parts) == 4 and parts[3] > 0 else 512.0
        sx, sy = width / vw, height / vh

        def _parse_color(col: str | None) -> tuple[int, int, int, int] | None:
            if not col or col.lower() == "none":
                return None
            c = col.strip()
            if c.startswith("#") and len(c) == 7:
                return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 255)
            return None

        for el in root.iter():
            tag = el.tag.split("}")[-1]
            fill = _parse_color(el.attrib.get("fill"))
            stroke = _parse_color(el.attrib.get("stroke"))
            sw = max(1, int(round(float(el.attrib.get("stroke-width", "2")) * min(sx, sy))))
            if tag == "rect":
                x = float(el.attrib.get("x", 0)) * sx
                y = float(el.attrib.get("y", 0)) * sy
                rw = float(el.attrib.get("width", 0)) * sx
                rh = float(el.attrib.get("height", 0)) * sy
                rx = float(el.attrib.get("rx", 0)) * min(sx, sy)
                draw.rounded_rectangle([x, y, x + rw, y + rh], radius=rx, fill=fill, outline=stroke, width=sw if stroke else 0)
            elif tag == "circle":
                cx = float(el.attrib.get("cx", 0)) * sx
                cy = float(el.attrib.get("cy", 0)) * sy
                r = float(el.attrib.get("r", 0)) * min(sx, sy)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=stroke, width=sw if stroke else 0)
            elif tag == "ellipse":
                cx = float(el.attrib.get("cx", 0)) * sx
                cy = float(el.attrib.get("cy", 0)) * sy
                rx = float(el.attrib.get("rx", 0)) * sx
                ry = float(el.attrib.get("ry", 0)) * sy
                draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill, outline=stroke, width=sw if stroke else 0)
            elif tag == "line":
                x1, y1 = float(el.attrib.get("x1", 0)) * sx, float(el.attrib.get("y1", 0)) * sy
                x2, y2 = float(el.attrib.get("x2", 0)) * sx, float(el.attrib.get("y2", 0)) * sy
                if stroke:
                    draw.line([x1, y1, x2, y2], fill=stroke, width=sw)
    except ET.ParseError:
        pass

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def export_svg_to_transparent_png(
    db: Session,
    creative_asset_id: str,
    payload: SvgExportPngRequest,
) -> CreativeAssetOut:
    item = db.get(CreativeAsset, creative_asset_id)
    if not item or not item.asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên.")
    if "svg" not in (item.asset.mime_type or "").lower():
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ xuất PNG trong suốt từ tài nguyên SVG.")

    storage_root = ensure_storage_root()
    src_path = storage_root / item.asset.relative_path
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Tệp SVG không tồn tại.")

    png_bytes = _rasterize_svg_to_transparent_png_bytes(src_path, payload.width, payload.height)
    new_item = _store_bytes_as_creative_asset(
        db,
        project_id=item.project_id,
        raw=png_bytes,
        filename=f"{Path(item.asset.original_filename or 'export').stem}_transparent.png",
        mime_type="image/png",
        title=f"{item.title} (PNG trong suốt)",
        asset_role=item.asset_role,
        asset_origin="LOCAL_ASSET",
        provider="inkscape_svg",
        provider_category="FREE_LOCAL",
        creation_method="LOCAL",
        original_prompt=item.original_prompt,
        reference_asset_ids=list(set((item.reference_asset_ids_json or []) + [item.asset_id])),
        license_note=item.license_note,
        commercial_usage_status=item.commercial_usage_status,
        target_aspect_ratio=_compute_aspect_ratio(payload.width, payload.height),
        bible_id=item.bible_id,
        scene_id=item.scene_id,
        expression_tag=item.expression_tag,
        pose_tag=item.pose_tag,
        lighting_variant=item.lighting_variant,
        version_no=item.version_no,
    )
    return _to_out(new_item)


def remove_backdrop_free_local(
    db: Session,
    creative_asset_id: str,
    payload: FreeBgRemoveRequest,
) -> CreativeAssetOut:
    """Lightweight CPU flood-fill backdrop removal (zero heavy AI models, ~2 MB RAM)
    ideal for solid white/colored backgrounds from Gemini/Firefly/Krita."""
    item = db.get(CreativeAsset, creative_asset_id)
    if not item or not item.asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên.")
    if "svg" in (item.asset.mime_type or "").lower():
        raise HTTPException(status_code=400, detail="Tệp SVG đã hỗ trợ nền trong suốt nguyên bản.")

    storage_root = ensure_storage_root()
    src_path = storage_root / item.asset.relative_path
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Tệp ảnh không tồn tại.")

    with Image.open(src_path) as img:
        rgba = img.convert("RGBA")
        arr = np.array(rgba, dtype=np.int16)
        h, w, _ = arr.shape
        # Sample 4 corners to find dominant backdrop color
        corners = np.array([arr[0, 0, :3], arr[0, w - 1, :3], arr[h - 1, 0, :3], arr[h - 1, w - 1, :3]])
        bg_rgb = np.median(corners, axis=0)
        dist = np.sqrt(np.sum((arr[:, :, :3] - bg_rgb) ** 2, axis=2))
        mask_candidate = dist <= float(payload.tolerance)

        # Edge-connected flood fill so interior white clothing/eyes are NEVER erased!
        visited = np.zeros((h, w), dtype=bool)
        stack: list[tuple[int, int]] = []
        for x in range(w):
            if mask_candidate[0, x]:
                stack.append((0, x))
            if mask_candidate[h - 1, x]:
                stack.append((h - 1, x))
        for y in range(h):
            if mask_candidate[y, 0]:
                stack.append((y, 0))
            if mask_candidate[y, w - 1]:
                stack.append((y, w - 1))

        while stack:
            cy, cx = stack.pop()
            if visited[cy, cx]:
                continue
            visited[cy, cx] = True
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and mask_candidate[ny, nx]:
                    stack.append((ny, nx))

        out_arr = arr.astype(np.uint8)
        out_arr[visited, 3] = 0
        out_img = Image.fromarray(out_arr, mode="RGBA")
        buf = BytesIO()
        out_img.save(buf, format="PNG")
        png_bytes = buf.getvalue()

    new_item = _store_bytes_as_creative_asset(
        db,
        project_id=item.project_id,
        raw=png_bytes,
        filename=f"{Path(item.asset.original_filename or 'cutout').stem}_nobg.png",
        mime_type="image/png",
        title=f"{item.title} (Đã tách nền cục bộ)",
        asset_role=item.asset_role,
        asset_origin=item.asset_origin,
        provider=item.provider,
        provider_category=item.provider_category,
        creation_method="LOCAL",
        model=item.model,
        source_url=item.source_url,
        original_prompt=item.original_prompt,
        reference_asset_ids=list(set((item.reference_asset_ids_json or []) + [item.asset_id])),
        license_note=item.license_note,
        commercial_usage_status=item.commercial_usage_status,
        target_aspect_ratio=item.aspect_ratio,
        bible_id=item.bible_id,
        scene_id=item.scene_id,
        expression_tag=item.expression_tag,
        pose_tag=item.pose_tag,
        lighting_variant=item.lighting_variant,
        version_no=item.version_no + 1,
    )
    return _to_out(new_item)


def update_creative_asset_metadata(
    db: Session,
    creative_asset_id: str,
    payload: CreativeAssetMetadataUpdate,
) -> CreativeAssetOut:
    item = db.get(CreativeAsset, creative_asset_id)
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên.")

    data = payload.model_dump(exclude_unset=True)
    if "reference_asset_ids" in data:
        item.reference_asset_ids_json = list(data.pop("reference_asset_ids") or [])
    for key, val in data.items():
        if hasattr(item, key):
            setattr(item, key, val)

    # Refresh Image QA whenever metadata or approval status changes
    qa = run_image_qa(db, item)
    item.qa_report_json = qa.model_dump()
    db.commit()
    db.refresh(item)
    return _to_out(item)


def bind_approved_environment_to_scene(
    db: Session,
    project_id: str,
    creative_asset_id: str,
    scene_id: str,
) -> CreativeAssetOut:
    """Enforce mandatory user approval gate before binding an environment background to a scene."""
    item = db.get(CreativeAsset, creative_asset_id)
    if not item or item.project_id != project_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên bối cảnh trong dự án.")
    if item.approval_status != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="Cần duyệt bối cảnh (APPROVED) trước khi gắn vào phân cảnh sản xuất!",
        )
    scene = db.get(Scene, scene_id)
    if not scene or scene.project_id != project_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy phân cảnh trong dự án.")

    item.scene_id = scene.id
    scene.selected_image_asset_id = item.asset_id
    qa = run_image_qa(db, item)
    item.qa_report_json = qa.model_dump()
    db.commit()
    db.refresh(item)
    return _to_out(item)


def get_creative_asset_studio_workspace(
    db: Session,
    project_id: str,
    role_filter: str | None = None,
) -> CreativeAssetStudioWorkspaceOut:
    _ensure_project(db, project_id)
    settings = get_settings()

    stmt = (
        select(CreativeAsset)
        .where(CreativeAsset.project_id == project_id)
        .order_by(CreativeAsset.created_at.desc())
    )
    if role_filter:
        stmt = stmt.where(CreativeAsset.asset_role == role_filter)
    items = db.scalars(stmt).all()

    bibles = db.scalars(
        select(ProjectBible)
        .where(ProjectBible.project_id == project_id)
        .order_by(ProjectBible.created_at.desc())
    ).all()
    char_bibles = [
        {"id": b.id, "name": b.name, "description": b.description, "locked": b.locked, "attributes": b.attributes_json}
        for b in bibles
        if b.bible_type == "CHARACTER"
    ]
    env_bibles = [
        {"id": b.id, "name": b.name, "description": b.description, "locked": b.locked, "attributes": b.attributes_json}
        for b in bibles
        if b.bible_type == "LOCATION"
    ]

    scenes = db.scalars(
        select(Scene).where(Scene.project_id == project_id).order_by(Scene.scene_order.asc())
    ).all()
    scene_rows = [
        {
            "id": s.id,
            "scene_order": s.scene_order,
            "title": s.title,
            "selected_image_asset_id": s.selected_image_asset_id,
        }
        for s in scenes
    ]

    return CreativeAssetStudioWorkspaceOut(
        project_id=project_id,
        free_only_policy={
            "audio_mode": settings.audio_mode,
            "allow_paid_providers": settings.allow_paid_providers,
            "allow_paid_api_calls": settings.allow_paid_api_calls,
            "enable_auto_billing": settings.enable_auto_billing,
        },
        providers=list_external_image_providers(),
        vector_and_raster_tools=list_vector_and_raster_tools(),
        assets=[_to_out(i) for i in items],
        character_bibles=char_bibles,
        environment_bibles=env_bibles,
        scenes=scene_rows,
    )
