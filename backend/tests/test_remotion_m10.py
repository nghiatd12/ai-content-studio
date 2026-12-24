from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_text_provider_dep
from app.main import app
from app.providers.base import (
    ConnectionTestResult,
    ProviderCapabilities,
    ProviderUsage,
    StructuredGenerationResult,
    TextGenerationProvider,
)
from app.schemas.remotion import StructuredAIMotionPlan, StructuredAIMotionSceneItem


class FakeRemotionPlannerProvider(TextGenerationProvider):
    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_text",
            display_name="Mock Gemini Planner",
            capability="TEXT",
            supports_structured_output=True,
        )

    def is_configured(self) -> bool:
        return True

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(ok=True, status="CONNECTED", message="OK")

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema,
        model: str | None = None,
        temperature: float = 0.7,
    ) -> StructuredGenerationResult:
        parsed = StructuredAIMotionPlan(
            cinematic_grade="OBSIDIAN_CYBER",
            accent_primary="#8B7CFF",
            accent_secondary="#55B8C8",
            scenes=[
                StructuredAIMotionSceneItem(
                    scene_code="SC-01",
                    headline="Bình minh thành phố công nghệ",
                    subheadline="Chuyến tàu sớm đưa lập trình viên vào guồng quay mới",
                    kicker="07:00 · BÌNH MINH",
                    highlight_words=["thành phố", "công nghệ"],
                    typography_animation="WORD_POP",
                    typography_position="TOP",
                    transition_in="FADE",
                    backdrop_type="TECH_CITY",
                    time_of_day="DAWN",
                    particles="BOKEH",
                    developer_pose="COMMUTE",
                    developer_mood="FOCUSED",
                    include_moving_train=True,
                    floating_icons=["CLOCK", "COFFEE", "CODE"],
                    time_badge="07:00 AM",
                ),
                StructuredAIMotionSceneItem(
                    scene_code="SC-02",
                    headline="Vượt bug và deploy thành công",
                    subheadline="Ánh đèn màn hình sáng rực khi sản phẩm ra mắt",
                    kicker="20:30 · DEPLOY",
                    highlight_words=["deploy", "thành công"],
                    typography_animation="SPRING_UP",
                    typography_position="TOP",
                    transition_in="SLIDE_LEFT",
                    backdrop_type="DEV_WORKSPACE",
                    time_of_day="NEON_NIGHT",
                    particles="CODE_RAIN",
                    developer_pose="DEPLOY_CELEBRATE",
                    developer_mood="EXCITED",
                    include_moving_train=False,
                    floating_icons=["ROCKET", "CHECK", "GIT"],
                    terminal_lines=["$ npm run build", "✓ Compiled 100%", "$ git push origin main"],
                    terminal_label="PRODUCTION · LIVE",
                    time_badge="20:30 PM",
                ),
            ],
        )
        return StructuredGenerationResult(
            data=parsed,
            model=model or "mock-gemini-remotion-planner",
            provider="gemini_text",
            usage=ProviderUsage(input_tokens=180, output_tokens=220, total_tokens=400),
            raw_text=parsed.model_dump_json(),
        )


def _make_tiny_mp4(path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        import os

        candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin" / "ffmpeg.exe"
        ffmpeg = str(candidate)
    subprocess.run(
        [
            ffmpeg,
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x1B2028:s=640x360:d=2",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
    )


def test_m10_remotion_config_modes_footage_and_approval(client: TestClient, tmp_path: Path) -> None:
    prev_override = client.app.dependency_overrides.get(get_text_provider_dep)  # type: ignore[attr-defined]
    client.app.dependency_overrides[get_text_provider_dep] = lambda: FakeRemotionPlannerProvider()  # type: ignore[attr-defined]
    try:
        proj = client.post(
            "/api/v1/projects",
            json={
                "title": "Demo Remotion M10",
                "aspect_ratio": "9:16",
                "platform": "TIKTOK",
                "target_duration_sec": 30,
                "brief": {"topic": "Một ngày của lập trình viên"},
            },
        )
        assert proj.status_code == 201
        pid = proj.json()["id"]

        # Add 2 scenes in storyboard
        s1 = client.post(
            f"/api/v1/projects/{pid}/storyboard/scenes",
            json={
                "title": "Bình minh trên chuyến tàu",
                "duration_sec": 4,
                "narration_text": "7 giờ sáng trên chuyến tàu đến công ty công nghệ.",
            },
        )
        assert s1.status_code == 201
        s2 = client.post(
            f"/api/v1/projects/{pid}/storyboard/scenes",
            json={
                "title": "Hoàn thành deploy tối muộn",
                "duration_sec": 4,
                "narration_text": "Sửa xong lỗi cuối cùng và phát hành thành công.",
            },
        )
        assert s2.status_code == 201
        scenes = s2.json()["scenes"]
        sc1_id = scenes[0]["id"]

        # 1. Get workspace & verify runtime status
        ws_res = client.get(f"/api/v1/projects/{pid}/remotion")
        assert ws_res.status_code == 200
        ws = ws_res.json()
        assert ws["runtime"]["node_available"] is True
        assert ws["runtime"]["remotion_installed"] is True
        assert "Remotion License" in ws["runtime"]["license_note"]
        assert len(ws["composition_record"]["composition"]["scenes"]) == 2

        # 2. Generate AI Motion Design config (mocked Gemini)
        gen_res = client.post(
            f"/api/v1/projects/{pid}/remotion/generate-config",
            json={
                "production_mode": "MOTION_GRAPHICS",
                "aspect_ratio": "9:16",
                "fps": 30,
                "use_ai": True,
                "style_direction": "Hoạt hình vector 2D cinematic",
            },
        )
        assert gen_res.status_code == 200, gen_res.text
        rec = gen_res.json()
        assert rec["version_no"] == 2
        assert rec["width"] == 1080 and rec["height"] == 1920
        assert rec["composition"]["scenes"][0]["typography"]["headline"] == "Bình minh thành phố công nghệ"
        assert any(a["kind"] == "MOVING_TRAIN" for a in rec["composition"]["scenes"][0]["actors"])

        # 3. Scene-level user edit & save (PUT)
        comp = rec["composition"]
        comp["scenes"][0]["typography"]["headline"] = "Khởi đầu ngày mới cùng mã nguồn"
        save_res = client.put(
            f"/api/v1/projects/{pid}/remotion",
            json={
                "production_mode": "MOTION_GRAPHICS",
                "aspect_ratio": "9:16",
                "fps": 60,
                "composition": comp,
            },
        )
        assert save_res.status_code == 200
        assert save_res.json()["fps"] == 60
        assert save_res.json()["version_no"] == 3

        # 4. Upload real footage onto SC-01 (REAL_FOOTAGE mode)
        mp4 = tmp_path / "real_commute.mp4"
        _make_tiny_mp4(mp4)
        with mp4.open("rb") as fh:
            up_res = client.post(
                f"/api/v1/projects/{pid}/remotion/upload-footage",
                data={"scene_id": sc1_id},
                files={"file": ("real_commute.mp4", fh, "video/mp4")},
            )
        assert up_res.status_code == 201
        up_data = up_res.json()
        assert up_data["production_mode"] == "REAL_FOOTAGE"
        assert up_data["composition"]["scenes"][0]["media_layer"]["media_type"] == "VIDEO"
        assert up_data["composition"]["scenes"][0]["media_layer"]["asset_url"].startswith("/api/v1/assets/")

        # 5. Approve composition
        app_res = client.post(
            f"/api/v1/projects/{pid}/remotion/approve",
            json={"user_note": "Duyệt cấu hình M10"},
        )
        assert app_res.status_code == 200
        assert app_res.json()["approval_status"] == "APPROVED"
    finally:
        if prev_override is not None:
            client.app.dependency_overrides[get_text_provider_dep] = prev_override  # type: ignore[attr-defined]
        else:
            client.app.dependency_overrides.pop(get_text_provider_dep, None)  # type: ignore[attr-defined]


def test_m10_real_remotion_mp4_render(client: TestClient) -> None:
    """Real Windows Remotion headless Chromium MP4 render verification (short 2s 1080x1920 clip)."""
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "Kiểm thử Render Remotion Thực Tế",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "brief": {"topic": "Kiểm thử tiếng Việt Remotion"},
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    sc = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={
            "title": "Thành phố công nghệ và đoàn tàu",
            "duration_sec": 2,
            "narration_text": "Một ngày của lập trình viên với phông chữ tiếng Việt chuẩn dấu.",
        },
    )
    assert sc.status_code == 201

    # Sync deterministically (0 API cost)
    sync_res = client.post(
        f"/api/v1/projects/{pid}/remotion/generate-config",
        json={
            "production_mode": "MOTION_GRAPHICS",
            "aspect_ratio": "9:16",
            "fps": 30,
            "use_ai": False,
        },
    )
    assert sync_res.status_code == 200

    # Real Remotion headless render!
    render_res = client.post(
        f"/api/v1/projects/{pid}/remotion/render",
        json={
            "title": "Smoke Test Remotion 1080x1920",
            "aspect_ratio": "9:16",
            "fps": 30,
            "production_mode": "MOTION_GRAPHICS",
        },
    )
    assert render_res.status_code == 201, render_res.text
    rendered = render_res.json()
    assert rendered["status"] == "SUCCEEDED"
    assert rendered["render_engine"] == "REMOTION"
    assert rendered["production_mode"] == "MOTION_GRAPHICS"
    assert rendered["target_width"] == 1080
    assert rendered["target_height"] == 1920
    assert rendered["size_bytes"] > 10_000
    assert rendered["duration_ms"] >= 1800
    assert rendered["video_codec"] == "h264"
    assert rendered["video_url"].startswith("/api/v1/assets/")

    # Confirm visible in Video Library (/api/v1/renders)
    lib_res = client.get(f"/api/v1/renders?project_id={pid}")
    assert lib_res.status_code == 200
    assert any(r["id"] == rendered["id"] and r["render_engine"] == "REMOTION" for r in lib_res.json())
