from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import httpx

logger = logging.getLogger("ai_content_studio.url_ingest")

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "music.youtube.com",
}
_TIKTOK_HOSTS = {
    "tiktok.com",
    "www.tiktok.com",
    "m.tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
}


@dataclass(slots=True)
class UrlMetadataResult:
    platform: str
    normalized_url: str
    external_id: str | None
    title: str
    creator_name: str | None
    thumbnail_url: str | None
    embed_html: str | None
    note: str


def detect_url_platform(url: str) -> tuple[str, str | None]:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL không hợp lệ. Vui lòng nhập liên kết bắt đầu bằng http:// hoặc https://.")

    host = parsed.netloc.lower().split(":")[0]
    if host in _YOUTUBE_HOSTS:
        video_id: str | None = None
        if host == "youtu.be":
            video_id = parsed.path.strip("/").split("/")[0] or None
        elif parsed.path.startswith("/shorts/"):
            video_id = parsed.path.removeprefix("/shorts/").split("/")[0] or None
        else:
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        return "YOUTUBE", video_id

    if host in _TIKTOK_HOSTS:
        m = re.search(r"/video/(\d+)", parsed.path)
        return "TIKTOK", m.group(1) if m else None

    return "OTHER", None


def fetch_official_oembed_metadata(url: str, fallback_title: str | None = None) -> UrlMetadataResult:
    """Fetch official YouTube/TikTok oEmbed metadata ONLY. Never scrapes or downloads media files."""
    platform, external_id = detect_url_platform(url)
    normalized = url.strip()

    oembed_endpoint: str | None = None
    if platform == "YOUTUBE":
        oembed_endpoint = "https://www.youtube.com/oembed"
    elif platform == "TIKTOK":
        oembed_endpoint = "https://www.tiktok.com/oembed"

    title = fallback_title or f"Video tham khảo ({platform})"
    creator_name: str | None = None
    thumbnail_url: str | None = None
    embed_html: str | None = None
    note = (
        "Đã ghi nhận URL tham khảo. Chính sách bản quyền & oEmbed chính thức không cung cấp tệp MP4 để phân tích khung hình. "
        "Để AI phân tích đầy đủ (keyframe, âm thanh, dòng thời gian), hãy tải lên tệp video bạn có quyền sử dụng hoặc nhập transcript."
    )

    if oembed_endpoint:
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                resp = client.get(oembed_endpoint, params={"url": normalized, "format": "json"})
                if resp.status_code == 200:
                    data = resp.json()
                    title = fallback_title or str(data.get("title") or title)
                    creator_name = data.get("author_name")
                    thumbnail_url = data.get("thumbnail_url")
                    embed_html = data.get("html")
                else:
                    logger.info("oEmbed returned status %s for %s", resp.status_code, platform)
        except Exception as exc:
            logger.info("oEmbed lookup unavailable (%s): %s", platform, exc)

    return UrlMetadataResult(
        platform=platform,
        normalized_url=normalized,
        external_id=external_id,
        title=title[:255],
        creator_name=str(creator_name)[:255] if creator_name else None,
        thumbnail_url=str(thumbnail_url) if thumbnail_url else None,
        embed_html=str(embed_html) if embed_html else None,
        note=note,
    )
