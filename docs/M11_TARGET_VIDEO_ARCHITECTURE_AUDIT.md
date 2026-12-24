# M11.0 — Target Video Production Engines Architecture Audit & Specification

> **Branch**: `feature/m11-target-video` (created cleanly after full source + SQLite backup in `storage/backups/pre_m11_safety_20261224_141246/`).
> **Workspace Root**: `C:\My Project\ai-content-studio` (extension of existing M0–M10.4; ZERO rebuild, ZERO destructive changes, `target-video/` files untouched).
> **Cost Policy**: Strict `FREE_ONLY` (`AUDIO_MODE=FREE_ONLY`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_PAID_API_CALLS=false`, `ENABLE_AUTO_BILLING=false`). All paid media APIs (`GeminiImageProvider`, `GoogleVeoVideoProvider`, `KlingVideoProvider`, `GeminiTTSProvider`, `GoogleImageProvider`, `Lyria`, `ElevenLabs`, `Mureka`) remain hard-blocked with HTTP 403.
> **Hardware Target**: Intel UHD Graphics 730 (~2 GB shared VRAM), 16 GB RAM, Windows, no NVIDIA/CUDA GPU.

---

## 1. Audited Reference Videos (Read-Only `ffprobe` Measurements)

| Reference | File in `target-video/` | Duration | Resolution | Aspect / FPS | Codecs | Size | Target Mode |
|---|---|---:|---|---|---|---|---|
| **Reference A** | `target-video/8633629345759.mp4` | **77.30 s** | `576 × 1024` | `9:16` · `30 FPS` | H.264 / AAC stereo 44.1 kHz | 12.71 MB | `EXPLAINER_2D` |
| **Reference B** | `target-video/8633628745691.mp4` | **128.48 s** | `576 × 1024` | `9:16` · `30 FPS` | H.264 / AAC stereo 44.1 kHz | 9.72 MB | `STYLIZED_3D_STORY` |

- Both reference files are compressed social-media exports (`576×1024`). Production export standard for AI Content Studio is **`1080 × 1920`, `30 FPS`, H.264 (`yuv420p`) + AAC stereo (`44.1/48 kHz`)**, preceded by **`540 × 960` / `720 × 1280` @ `15 FPS`** low-resolution preview.
- Original files in `target-video/` are strictly read-only; zero watermarks, characters, logos, or frames are copied into production assets.

---

## 2. Existing M0–M10.4 Reuse Map vs M11 Additions

| Layer | Existing Reusable Modules (Preserved Untouched) | New M11 Extensions |
|---|---|---|
| **Core Backend & Persistence** | FastAPI, SQLAlchemy 2.x, SQLite + Alembic head `0012_m10_4_visual_diversity_engine`, persistent job queue (`GenerationJob`, `JobEvent`), `Asset`, `MotionComposition`, `RenderOutput`, `AudioTrack`, `CaptionTrack`, `StyleBlueprint`, `ProjectBible`, `VisualCandidate`, `VisualCreativeBrief` | **Zero breaking migration required for M11.1**: `motion_compositions.production_mode` (`String(32)`) already supports `"EXPLAINER_2D"` (12 chars) and `"STYLIZED_3D_STORY"` (17 chars); `composition_json` stores validated Pydantic JSON; `render_outputs.production_mode` (`String(32)`) already stores both modes. Optional additive migration `0013` reserved only if M11.3 adds dedicated GLB registry columns. |
| **Audio & Caption Pipeline** | Separate `VOICEOVER` / `MUSIC` / `SFX` tracks in `AudioTrack`, automatic music ducking in `AIContentStudioVideo.tsx`, Librosa local DSP, `CaptionTrack` (`words.json`, `captions.ass`, `SEMANTIC_PHRASE`, strict provenance `PROVIDER_SYNCED` / `AUDIO_ANALYSIS_DRAFT` / `USER_EDITED`) | Dedicated `WordHighlightCaption` (M11.1 `EXPLAINER_2D`) and `SubtitleOverlay` (M11.2 `STYLIZED_3D_STORY`) bound directly to structured `caption_segments` & timing provenance. |
| **Remotion Render Runtime** | `remotion/scripts/render-video.mjs` (local HTTP media server, Chrome/Edge detection, webpack cache, `ANGLE` + `swiftshader` fallback, `REMOTION_CONCURRENCY` control) | Add `EXPLAINER_2D` (M11.1: pure SVG/React, zero WebGL overhead) and `STYLIZED_3D_STORY` (M11.2: low-poly toon Three.js/R3F + `GLTFLoader`, `dpr={1}`, `concurrency=1`). |
| **Visual QA & Creative Memory** | `StyleBlueprint`, `ProjectBible`, `VisualQAReport` (11 checks), Contact Sheet PNG builder, FFmpeg/Pillow pixel border check | Add `REFERENCE_A_STYLE_BLUEPRINT.md`, `REFERENCE_B_STYLE_BLUEPRINT.md`, and M11.1/M11.2 multi-scene rendered-frame Contact Sheet + QA report (`text_overflow`, `missing_assets`, `black_borders`, `audio_video_sync`, `free_only_compliance`, `codec_aspect`). |
| **Frontend UI (Obsidian Suite)** | 16 Stitch routes + `GenerationCenterPage` tabs (`VisualDiversityStudioPanel`, `FlatVectorMusicVideoPanel`, `RemotionStudioPanel`, `FilmmakingPipelinePanel`, `MusicLyricsStudioPanel`, `GoogleFlowBridgePanel`) | Add dedicated tab **`Giải Thích 2D (M11.1)`** (`Explainer2DStudioPanel.tsx`) and later **`Kể Chuyện 3D (M11.2)`** (`Stylized3DStoryPanel.tsx`) — preserving every existing tab intact. |

---

## 3. Structured Data Contracts (Pydantic v2)

### 3.1 Project-Level Contract (`Explainer2DProjectConfig`)
- `project_id: str`
- `production_mode: Literal["EXPLAINER_2D", "STYLIZED_3D_STORY"]`
- `aspect_ratio: Literal["9:16", "16:9"] = "9:16"`
- `fps: Literal[15, 24, 30] = 30`
- `target_duration_seconds: float` (`60–90s` target for Demo A/B)
- `language: str = "vi"`
- `visual_bible_id: str | None`
- `audio_mode: Literal["NARRATION", "HYBRID"] = "NARRATION"`
- `approval_status: Literal["DRAFT", "APPROVED"]`

### 3.2 Scene-Level Contract (`Explainer2DSceneContract` / `Stylized3DSceneContract`)
- `scene_id: str`, `scene_index: int`, `purpose: str`, `duration_seconds: float`
- `narration_segment: str`
- `caption_segments: list[CaptionSegmentSpec]` (with explicit `timing_provenance: Literal["PROVIDER_SYNCED", "AUDIO_ANALYSIS_DRAFT", "USER_EDITED"]`)
- `environment_id: str` (e.g. `BIO_FILTRATION_GARDEN`, `SOLAR_HOUSE_GRID`, `AQUAPONICS_LOOP`, `WATER_CYCLE_BASIN`, `CUSTOM`)
- `character_ids: list[str]`, `asset_ids: list[str]`
- `shot_type: str` (`ESTABLISHING_PAN`, `CUTAWAY_CLOSEUP`, `SURFACE_MEDIUM`, `SPLIT_DIAGRAM`, `FINAL_OVERVIEW`)
- `camera_position`, `camera_target`, `camera_motion` (`PAN_X`, `ZOOM_CUTAWAY`, `HOLD_STEADY`, `REVEAL_WIDE`)
- `character_actions: list[dict]`, `object_actions: list[dict]` (explicit dynamic state per object: `IDLE | ACTIVE | GROWING | WARNING | OPTIMAL`)
- `cutaway_config: dict` (underground/underwater strata, water level, clarity/color state, pipes, roots, rising bubbles, flow particles)
- `arrows: list[dict]` (`ProcessArrow`), `connectors: list[dict]` (`CauseEffectConnector`), `callouts: list[dict]` (`CalloutLabel`), `step_badge: dict | None` (`StepNumber`), `diagram_overlay: dict | None` (`DiagramOverlay`)
- `lighting_preset`, `color_palette`, `composition_layout`, `transition_in`, `transition_out`, `render_component: Literal["EXPLAINER_2D", "STYLIZED_3D_STORY"]`

---

## 4. API Contracts (M11.1 `EXPLAINER_2D`)

Mounted cleanly under `/api/v1/explainer-2d`:
- `GET /api/v1/explainer-2d/catalog` — returns reusable environment themes, cutaway presets, 14 animated 2D object types & states, character actions, caption provenance definitions, and `FREE_ONLY` status.
- `POST /api/v1/explainer-2d/projects/{project_id}/generate` — builds a data-driven `EXPLAINER_2D` storyboard JSON & saves into `MotionComposition` (`production_mode="EXPLAINER_2D"`). Supports any user topic & custom steps (zero hardcoded demo lock-in).
- `PUT /api/v1/explainer-2d/projects/{project_id}/scenes/{scene_id}` — updates a single scene's cutaway/objects/callouts/captions without regenerating other approved scenes.
- `POST /api/v1/explainer-2d/projects/{project_id}/render` — runs sequential preview (`540×960 @ 15fps`) or final (`1080×1920 @ 30fps`, H.264/AAC), generates rendered-frame **Contact Sheet PNG**, and executes full M11.1 **Visual & Technical QA** (`text_overflow`, `missing_assets`, `black_borders`, `audio_video_sync`, `codec_aspect`, `free_only_compliance`).

---

## 5. Hardware Budget & Open-Source Licenses (Intel UHD 730 · 16 GB RAM)

- **M11.1 (`EXPLAINER_2D`)**: Pure SVG + React + Remotion (`0` WebGL contexts, `REMOTION_CONCURRENCY=2`, peak RAM < 2.5 GB, renders 72s 1080×1920 in ~2–3 minutes).
- **M11.2 (`STYLIZED_3D_STORY`)**: Low-poly toon Three.js (`<15,000` triangles/scene, `dpr={1}`, shadow map ≤ 512px or hemisphere/directional toon shading, `REMOTION_CONCURRENCY=1`, ANGLE + SwiftShader fallback, sequential rendering).
- **Licenses Verified**: React 18 (MIT), Three.js 0.172 (MIT), `@react-three/fiber` (MIT), `@fontsource/be-vietnam-pro` (OFL-1.1), FFmpeg (LGPL/GPL CLI), Pillow (HPND), Remotion (Remotion Free License for individuals/small teams ≤3 people — documented in `RemotionRuntimeStatus.license_note`). Zero local multi-GB AI models downloaded.
