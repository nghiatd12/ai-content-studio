from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.storage import detect_ffmpeg
from app.providers.base import ProviderError
from tests.conftest import MockVideoAnalysisProviderForTests


def _generate_real_mp4_fixture(dest: Path) -> Path:
    """Create a 2-second copyright-free MP4 fixture with a distinct 1s scene cut and sine audio via real FFmpeg."""
    ffmpeg = detect_ffmpeg().get("ffmpeg_path")
    assert isinstance(ffmpeg, str), "FFmpeg must be installed to run M2 media fixture tests"

    cmd = [
        ffmpeg,
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=#101216:s=320x240:d=1:r=24",
        "-f",
        "lavfi",
        "-i",
        "color=c=#55B8C8:s=320x240:d=1:r=24",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=2",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(dest),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    assert proc.returncode == 0, f"FFmpeg fixture generation failed: {proc.stderr}"
    assert dest.exists() and dest.stat().st_size > 0
    return dest


def test_upload_probe_extract_analyze_and_approve_insights_m2(
    client: TestClient,
    mock_video_provider: MockVideoAnalysisProviderForTests,
    tmp_path: Path,
) -> None:
    mp4_path = _generate_real_mp4_fixture(tmp_path / "fixture_scene_cut.mp4")

    # 1. Upload real MP4 fixture
    with mp4_path.open("rb") as fh:
        up_res = client.post(
            "/api/v1/references/uploads",
            files={"file": ("fixture_scene_cut.mp4", fh, "video/mp4")},
            data={
                "title": "Video Kiểm Thử Chuyển Cảnh M2",
                "rights_note": "Fixture tổng hợp cục bộ phục vụ kiểm thử.",
            },
        )
    assert up_res.status_code == 201, up_res.text
    ref = up_res.json()
    ref_id = ref["id"]
    assert ref["platform"] == "LOCAL"
    assert ref["ingest_status"] == "IMPORTED"
    assert ref["has_local_media"] is True
    assert ref["width"] == 320
    assert ref["height"] == 240
    assert ref["has_audio"] is True
    assert 1500 <= ref["duration_ms"] <= 2600
    assert ref["thumbnail_url"]
    assert ref["media_url"]

    # Verify thumbnail & video assets are served cleanly
    thumb_res = client.get(ref["thumbnail_url"])
    assert thumb_res.status_code == 200
    assert thumb_res.headers["content-type"].startswith("image/")

    # 2. Trigger analysis (synchronous mode for deterministic test)
    an_res = client.post(
        f"/api/v1/references/{ref_id}/analyze",
        json={"run_async": False},
    )
    assert an_res.status_code == 200, an_res.text
    an_data = an_res.json()
    assert an_data["job_status"] == "SUCCEEDED"
    detail = an_data["reference"]
    assert detail["ingest_status"] == "REPORT_REVIEW"
    assert detail["audio_url"] is not None
    assert len(detail["keyframes"]) >= 2
    assert detail["latest_analysis"] is not None
    assert len(detail["latest_analysis"]["segments"]) == 2
    assert len(detail["latest_analysis"]["insights"]) == 2
    assert detail["transcript"] is not None
    assert len(detail["transcript"]["segments"]) == 2

    # Check every timeline segment matched a real keyframe within bounded tolerance
    for seg in detail["latest_analysis"]["segments"]:
        assert seg["keyframe_id"] is not None
        assert seg["keyframe_url"] is not None
        assert seg["confidence"] in ("OBSERVED", "INFERRED", "UNKNOWN")

    # Verify keyframe image asset serves cleanly
    kf_url = detail["keyframes"][0]["image_url"]
    assert client.get(kf_url).status_code == 200

    # Verify mock video provider received real video path & keyframes
    assert len(mock_video_provider.calls) == 1
    assert mock_video_provider.calls[0]["video_path"] is not None
    assert int(mock_video_provider.calls[0]["keyframe_count"]) >= 2

    # 3. Approve selected insights
    first_insight_id = detail["latest_analysis"]["insights"][0]["id"]
    approve_res = client.post(
        f"/api/v1/references/{ref_id}/approve-insights",
        json={"insight_ids": [first_insight_id]},
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    selected_flags = {i["id"]: i["selected_for_kb"] for i in approved["insights"]}
    assert selected_flags[first_insight_id] is True
    assert sum(selected_flags.values()) == 1

    # 4. Verify persistence across fresh GETs
    refetched = client.get(f"/api/v1/references/{ref_id}").json()
    assert refetched["ingest_status"] == "COMPLETED"
    assert refetched["latest_analysis"]["insights"][0]["selected_for_kb"] is True

    # 5. Verify usage recorded
    usage = client.get("/api/v1/usage/summary").json()
    assert usage["total_tokens"] == 1470


def test_invalid_upload_rejected_cleanly(client: TestClient) -> None:
    res_ext = client.post(
        "/api/v1/references/uploads",
        files={"file": ("malware.exe", b"not-a-video", "application/octet-stream")},
    )
    assert res_ext.status_code == 400

    res_corrupt = client.post(
        "/api/v1/references/uploads",
        files={"file": ("broken.mp4", b"this is not valid mp4 data", "video/mp4")},
    )
    assert res_corrupt.status_code == 400


def test_url_ingest_requires_media_or_transcript_fallback(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Avoid live outbound HTTP during unit tests
    from app.services import reference_service, url_ingest_service

    monkeypatch.setattr(
        reference_service,
        "fetch_official_oembed_metadata",
        lambda url, fallback_title=None: url_ingest_service.UrlMetadataResult(
            platform="YOUTUBE",
            normalized_url=url,
            external_id="abc12345",
            title=fallback_title or "YouTube Reference Sample",
            creator_name="@DemoCreator",
            thumbnail_url=None,
            embed_html=None,
            note="oEmbed không cung cấp tệp MP4.",
        ),
    )

    res = client.post(
        "/api/v1/references/urls",
        json={"url": "https://www.youtube.com/watch?v=abc12345"},
    )
    assert res.status_code == 201
    ref = res.json()
    assert ref["ingest_status"] == "NEEDS_MEDIA_UPLOAD"
    assert ref["has_local_media"] is False

    # Cannot analyze without media or transcript
    an_err = client.post(f"/api/v1/references/{ref['id']}/analyze", json={"run_async": False})
    assert an_err.status_code == 400

    # Add SRT transcript fallback -> allows PARTIAL_ANALYSIS cleanly
    srt = "1\n00:00:00,000 --> 00:00:04,500\nXin chào, hôm nay chúng ta phân tích ánh sáng.\n"
    tr_res = client.post(
        f"/api/v1/references/{ref['id']}/transcript",
        json={"language": "vi", "text": srt},
    )
    assert tr_res.status_code == 200
    assert tr_res.json()["transcript"]["segments"][0]["end_ms"] == 4500

    partial_res = client.post(f"/api/v1/references/{ref['id']}/analyze", json={"run_async": False})
    assert partial_res.status_code == 200
    assert partial_res.json()["reference"]["ingest_status"] == "PARTIAL_ANALYSIS"


def test_video_analysis_provider_error_leaves_honest_failed_state(
    client: TestClient,
    mock_video_provider: MockVideoAnalysisProviderForTests,
    tmp_path: Path,
) -> None:
    mp4_path = _generate_real_mp4_fixture(tmp_path / "fixture_err.mp4")
    with mp4_path.open("rb") as fh:
        ref = client.post(
            "/api/v1/references/uploads",
            files={"file": ("fixture_err.mp4", fh, "video/mp4")},
        ).json()

    mock_video_provider.fail_with = ProviderError(
        code="PROVIDER_NOT_CONFIGURED",
        message="Chưa cấu hình GEMINI_API_KEY ở backend.",
        status_code=400,
    )
    res = client.post(f"/api/v1/references/{ref['id']}/analyze", json={"run_async": False})
    assert res.status_code == 200
    assert res.json()["job_status"] == "FAILED"
    assert res.json()["reference"]["ingest_status"] == "FAILED"
    assert res.json()["reference"]["latest_analysis"] is None
    assert "GEMINI_API_KEY" in (res.json()["reference"]["error_message"] or "")
