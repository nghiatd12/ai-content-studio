from __future__ import annotations

import io
import json
import subprocess
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.core.storage import detect_ffmpeg
from app.providers.google_flow_manual import GOOGLE_FLOW_URL, GoogleFlowManualProvider


def _make_png_bytes(color: tuple[int, int, int] = (85, 184, 200)) -> bytes:
    img = Image.new("RGB", (320, 180), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_mp4_bytes(tmp_path: Path, name: str = "clip.mp4", color: str = "#55b8c8") -> bytes:
    ffmpeg_bin = str(detect_ffmpeg().get("ffmpeg_path") or "ffmpeg")
    out = tmp_path / name
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f", "lavfi",
            "-i", f"color=c={color}:s=640x360:r=24:d=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out.read_bytes()


def test_google_flow_manual_provider_is_human_in_the_loop_only() -> None:
    provider = GoogleFlowManualProvider()
    assert provider.is_configured() is True
    assert GOOGLE_FLOW_URL in provider.capability_spec().notes
    conn = provider.test_connection()
    assert conn.ok is True
    assert conn.status == "READY"


def test_google_flow_bridge_full_workflow_and_cost_separation(
    client: TestClient,
    tmp_path: Path,
) -> None:
    # 1. Create project + 2 storyboard scenes + Character Bible with reference image
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Dự án Flow Bridge Pro", "aspect_ratio": "16:9", "target_duration_sec": 60},
    ).json()
    pid = proj["id"]

    s1 = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={
            "title": "Mở đầu phòng thí nghiệm",
            "duration_sec": 4,
            "narration_text": "Khám phá trạm nghiên cứu lượng tử.",
            "video_prompt": "Slow cinematic dolly into dark obsidian laboratory with cyan glow",
        },
    ).json()["scenes"][0]
    s2 = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={
            "title": "Cận cảnh nhân vật chính",
            "duration_sec": 4,
            "narration_text": "Tiến sĩ Minh quan sát màn hình.",
            "video_prompt": "Close-up of scientist inspecting holographic readout",
        },
    ).json()["scenes"][1]

    char = client.post(
        f"/api/v1/projects/{pid}/bibles",
        json={
            "bible_type": "CHARACTER",
            "name": "Tiến sĩ Minh",
            "description": "Áo khoác phòng lab tối màu, kính gọng mảnh",
            "attributes_json": {"costume": "Áo lab đen viền xám", "prompt_keywords": "Vietnamese scientist dark lab coat"},
            "locked": True,
        },
    ).json()
    client.post(
        f"/api/v1/projects/{pid}/bibles/{char['id']}/reference-image",
        files={"file": ("dr_minh.png", _make_png_bytes(), "image/png")},
    )

    # 2. Flow Bridge workspace defaults to google_flow_manual (Google AI Pro)
    ws = client.get(f"/api/v1/projects/{pid}/flow-bridge").json()
    assert ws["flow_url"] == "https://labs.google/fx/tools/flow"
    assert ws["default_provider_key"] == "google_flow_manual"
    assert ws["prefer_google_flow_subscription"] is True
    assert ws["enable_paid_video_api"] is False
    assert len(ws["scenes"]) == 2
    assert "Tiến sĩ Minh" in ws["scenes"][0]["prepared_prompt"]
    assert len(ws["scenes"][0]["character_references"]) == 1

    # 3. Export single-scene package & full-project package ZIPs
    sc_pkg = client.post(f"/api/v1/projects/{pid}/flow-bridge/scenes/{s1['id']}/package")
    assert sc_pkg.status_code == 200
    sc_zip = client.get(sc_pkg.json()["download_url"])
    assert sc_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(sc_zip.content), "r") as zf:
        assert "FLOW_PROMPT.txt" in zf.namelist()
        assert "flow_package_manifest.json" in zf.namelist()
        assert "SCENE_GUIDE.md" in zf.namelist()
        assert any(n.startswith("references/char_") for n in zf.namelist())

    proj_pkg = client.post(f"/api/v1/projects/{pid}/flow-bridge/export-all")
    assert proj_pkg.status_code == 200
    assert proj_pkg.json()["scenes_exported"] == 2
    proj_zip = client.get(proj_pkg.json()["download_url"])
    with zipfile.ZipFile(io.BytesIO(proj_zip.content), "r") as zf:
        names = zf.namelist()
        assert "PROJECT_FLOW_GUIDE.md" in names
        assert "SC-01/FLOW_PROMPT.txt" in names
        assert "SC-02/FLOW_PROMPT.txt" in names

    # 4. Batch import 2 MP4 clips at once with auto-matching filenames (SC-01 & SC-02)
    clip1 = _make_mp4_bytes(tmp_path, "SC-01_take_a.mp4", "#232a34")
    clip2 = _make_mp4_bytes(tmp_path, "SC-02_take_a.mp4", "#2a039d")
    batch = client.post(
        f"/api/v1/projects/{pid}/flow-bridge/import-batch",
        data={"billing_source": "SUBSCRIPTION_CREDITS", "source_model": "veo-flow-pro"},
        files=[
            ("files", ("SC-01_take_a.mp4", clip1, "video/mp4")),
            ("files", ("SC-02_take_a.mp4", clip2, "video/mp4")),
        ],
    )
    assert batch.status_code == 201
    bdata = batch.json()
    assert bdata["imported_count"] == 2
    assert bdata["results"][0]["scene_code"] == "SC-01"
    assert bdata["results"][1]["scene_code"] == "SC-02"
    take_s1_id = bdata["results"][0]["take"]["id"]
    take_s2_id = bdata["results"][1]["take"]["id"]

    # 5. Select & lock Take #1 on SC-01 -> must NOT be overwritten, rejected, or deleted!
    locked = client.patch(
        f"/api/v1/projects/{pid}/video-takes/{take_s1_id}",
        json={"status": "SELECTED", "approval_locked": True, "is_favorite": True},
    )
    assert locked.status_code == 200
    assert locked.json()["approval_locked"] is True

    # Importing another clip for SC-01 appends Take #2 as READY without touching locked Take #1!
    clip1_b = _make_mp4_bytes(tmp_path, "SC-01_take_b.mp4", "#47c992")
    batch2 = client.post(
        f"/api/v1/projects/{pid}/flow-bridge/import-batch",
        data={"scene_id": s1["id"], "billing_source": "SUBSCRIPTION_CREDITS"},
        files=[("files", ("SC-01_take_b.mp4", clip1_b, "video/mp4"))],
    )
    assert batch2.status_code == 201
    assert batch2.json()["preserved_approved_takes"] >= 1
    take_s1_b_id = batch2.json()["results"][0]["take"]["id"]

    # Attempting to overwrite locked take by selecting take_s1_b or deleting take_s1 must fail!
    assert client.patch(f"/api/v1/projects/{pid}/video-takes/{take_s1_b_id}", json={"status": "SELECTED"}).status_code == 400
    assert client.delete(f"/api/v1/projects/{pid}/video-takes/{take_s1_id}").status_code == 400

    # Select Take on SC-02 and execute REAL FFmpeg render -> full 9-step acceptance criteria PASS!
    assert client.patch(f"/api/v1/projects/{pid}/video-takes/{take_s2_id}", json={"status": "SELECTED"}).status_code == 200
    render = client.post(
        f"/api/v1/projects/{pid}/render",
        json={"title": "Flow Bridge Final MP4", "preset": "16:9_720P", "burn_subtitles": False, "audio_ducking": True, "transition_type": "FADE"},
    )
    assert render.status_code == 201
    assert render.json()["status"] == "SUCCEEDED"

    # 6. Verify 3-way Cost Management: Subscription credits tracked separately, 0 USD API cost!
    usage = client.get("/api/v1/usage/summary").json()
    assert usage["subscription_requests"] >= 2
    assert usage["total_estimated_cost_usd"] is None  # Zero API billing cost from Flow!
    billing_map = {b["billing_source"]: b for b in usage["by_billing_source"]}
    assert billing_map["SUBSCRIPTION_CREDITS"]["requests"] >= 2
    assert billing_map["SUBSCRIPTION_CREDITS"]["api_cost_usd"] == 0.0


def test_google_takeout_adaptive_zip_archive_import(
    client: TestClient,
    tmp_path: Path,
) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Dự án Takeout Archive", "aspect_ratio": "16:9", "target_duration_sec": 60},
    ).json()
    pid = proj["id"]
    client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Cảnh 1", "duration_sec": 3},
    )
    client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Cảnh 2", "duration_sec": 3},
    )
    client.post(
        f"/api/v1/projects/{pid}/bibles",
        json={"bible_type": "CHARACTER", "name": "Lyra", "description": "Phi hành gia", "locked": True},
    )

    # Build a realistic non-rigid Google Takeout-style ZIP archive with nested folders,
    # video + JSON sidecar metadata, image + prompt metadata, and an unrecognized .csv file
    clip_bytes = _make_mp4_bytes(tmp_path, "takeout_vid.mp4")
    img_bytes = _make_png_bytes((139, 124, 255))

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/Flow/ProjectA/clip_alpha.mp4", clip_bytes)
        zf.writestr(
            "Takeout/Flow/ProjectA/clip_alpha.mp4.json",
            json.dumps(
                {
                    "generationPrompt": "Orbiting camera around neon station",
                    "modelName": "veo-3-flow",
                    "scene_code": "SC-02",
                    "characters": ["Lyra"],
                }
            ),
        )
        zf.writestr("Takeout/Flow/Images/Lyra_concept.png", img_bytes)
        zf.writestr(
            "Takeout/Flow/Images/Lyra_concept.json",
            json.dumps({"prompt": "Portrait of Lyra in neon control room", "characters": ["Lyra"]}),
        )
        zf.writestr("Takeout/Flow/unknown_export_table.csv", "col1,col2\n1,2\n")

    resp = client.post(
        f"/api/v1/projects/{pid}/flow-bridge/import-archive",
        data={"billing_source": "SUBSCRIPTION_CREDITS"},
        files={"file": ("takeout_flow_export.zip", zip_buf.getvalue(), "application/zip")},
    )
    assert resp.status_code == 201
    report = resp.json()
    assert report["metadata_files_parsed"] == 2
    assert len(report["imported_videos"]) == 1
    assert report["imported_videos"][0]["scene_code"] == "SC-02"
    assert report["imported_videos"][0]["extracted_prompt"] == "Orbiting camera around neon station"
    assert report["imported_videos"][0]["extracted_model"] == "veo-3-flow"
    assert len(report["imported_images"]) == 1
    assert report["imported_images"][0]["matched_character"] == "Lyra"
    assert len(report["unrecognized_entries"]) == 1
    assert "unknown_export_table.csv" in report["unrecognized_entries"][0]["archive_path"]
