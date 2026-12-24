# M10.4 — Advanced Visual Quality & Diversity Engine Specification

> **Status**: Implementing (Extension on top of completed M0–M10.3; zero destructive rewrites; zero broken existing workflows).
> **Hardware Baseline**: Windows · Intel UHD Graphics 730 (~2 GB shared VRAM) · 16 GB RAM · No NVIDIA/CUDA GPU.
> **Cost Policy**: Strict `FREE_ONLY` compliance (`ALLOW_PAID_API_CALLS=false`, `ALLOW_PAID_PROVIDERS=false`). Paid external image APIs (`GoogleImageProvider`) are hard-blocked unless the user explicitly disables `FREE_ONLY`, provides credentials, and confirms cost. Zero local diffusion models.

---

## 1. Requirements

1. **8 Distinct Visual Styles (Visual Style Engine)** — each with a dedicated 13-field Style Blueprint (`art_direction`, `visual_language`, `color_palette`, `lighting`, `composition`, `texture`, `character_design`, `environment_design`, `camera_language`, `motion_style`, `typography`, `background_treatment`, `transition_style`) AND distinct rendering/composition behavior (not recolors of one template):
   1. `FLAT_VECTOR_2D` — Flat Vector 2D (crisp solid color blocks, bold silhouettes, kinetic typography, zero photorealistic filters)
   2. `CINEMATIC_2_5D_ILLUSTRATION` — 2.5D Cinematic Illustration (multi-plane painted parallax depth layers: sky, far mountains/city, midground architecture, hero character plane, foreground silhouettes, atmospheric haze, warm rim light, floating particles, layered depth-aware camera)
   3. `PREMIUM_3D_CARTOON` — Premium 3D Cartoon (sculpted soft-shaded Three.js 3D characters + whimsical 3D worlds + 3-point warm/cool studio key-rim-fill lighting + dynamic orbit/dolly/tracking camera)
   4. `ORIGINAL_ANIME_INSPIRED` — Original Anime-inspired (cel-shaded dramatic sky gradients, diagonal dynamic speed lines & drifting petals, expressive silhouette framing)
   5. `PHOTOREALISTIC_CINEMATIC` — Photorealistic Cinematic (high-contrast keyframe plates with layered parallax, anamorphic vignette, selective exposure/contrast/temperature/grain look-dev)
   6. `MODERN_INFOGRAPHIC` — Modern Infographic (editorial Swiss grid, animated data cards, geometric callouts, precision typography)
   7. `PAINTERLY_ILLUSTRATION` — Painterly Illustration (gouache/watercolor organic brush edges, layered depth planes, warm golden atmosphere)
   8. `REALISTIC_DAILY_VLOG` — Realistic Daily Vlog (natural daylight look-dev, subtle handheld motion easing, authentic candid framing)

2. **Creative Director Engine (Visual Creative Brief + Approval Gate)**
   - Inputs: `topic`, `script`, `target_audience`, `video_duration`, `platform`, `selected_reference_styles`, `desired_emotions`, plus Creative Memory selections (reference videos, Style Blueprints, Character profiles, Environment presets, color palettes, shot presets, animation presets).
   - Produces a structured 10-field **Visual Creative Brief** persisted in `visual_creative_briefs` with honest `generation_source` (`GEMINI_API` only when explicitly enabled + key configured, otherwise `STRUCTURED_LOCAL_DIRECTOR`) and mandatory user review/approval (`DRAFT` → `APPROVED`).

3. **Advanced Asset Library, Improved Character Bible (11 fields) & Environment Bible (10 fields)**
   - Supports 11 asset categories (`CHARACTER`, `ENVIRONMENT`, `BACKGROUND`, `OBJECT`, `PROP`, `ILLUSTRATION`, `SVG_GRAPHIC`, `PNG_TRANSPARENT`, `TEXTURE`, `REFERENCE_FRAME`, `VFX`) with full provenance (`asset_id`, `source_provider`, `model`, `prompt`, `style_blueprint_id`, `project_id`, `reference_images`, `generation_version`, `usage_rights_note`, `resolution`, `created_at`).
   - Preserves original generated/imported files and supports multi-candidate comparison.
   - Reusable **Character Bible** (`identity`, `facial_features`, `hair`, `clothing`, `body_proportions`, `color_palette`, `art_style`, `reference_images`, `expression_sheet`, `pose_sheet`, `voice_profile`) and **Environment Bible** (`location`, `architecture`, `lighting`, `weather`, `time_of_day`, `background_objects`, `depth_layers`, `color_palette`, `atmosphere`, `reference_frames`).

4. **Scene Composition Engine (15 Shot Types + Shot Diversity Report)**
   - 15 distinct shot/composition modes: `WIDE_ESTABLISHING`, `MEDIUM`, `CLOSE_UP`, `EXTREME_CLOSE_UP`, `OVER_THE_SHOULDER`, `BIRDS_EYE`, `LOW_ANGLE`, `HIGH_ANGLE`, `TRACKING`, `DOLLY_IN`, `DOLLY_OUT`, `ORBIT`, `FOREGROUND_COMPOSITION`, `SYMMETRICAL`, `DIAGONAL`.
   - Automated **Shot Diversity Report** flags repeated camera angles or identical subject screen positions across consecutive scenes before rendering.

5. **Visual Quality Gates (Keyframe Candidate Review Workflow)**
   - Generate up to **3 candidates** per important scene via `LocalAssetProvider` (`FREE_LOCAL`), import manually via `ManualImageImportProvider` (`FREE_WEB_MANUAL` from Google AI Studio / Google Flow), or call `GoogleImageProvider` (ONLY when `FREE_ONLY=false` + explicit user cost confirmation).
   - Compare candidates side-by-side with automated quantitative diff metrics (luminance, contrast, saturation, composition balance, dominant palette), attach revision notes, select & **approve** the final keyframe. Only approved keyframes proceed to animation!

6. **Cinematic Look Development (13 Selective Controls) & Layered Motion/Depth**
   - 13 controls: `exposure`, `contrast`, `saturation`, `temperature`, `tint`, `color_grading`, `bloom`, `depth_of_field`, `vignette`, `film_grain`, `ambient_lighting`, `shadows`, `highlights`.
   - Style-aware sanitization: disables inappropriate photorealistic bloom/grain/DoF in `FLAT_VECTOR_2D`.
   - Independent multi-layer parallax & depth-aware animation in Remotion (`Layered25DSceneStage.tsx`) and upgraded Three.js Studio Cartoon lighting/sculpted world (`Premium3DCartoonStage.tsx` / `ThreeDSceneStage.tsx`).

7. **11-Point Automated Visual QA & Contact Sheet**
   - Checks: `image_resolution`, `text_clipping`, `unwanted_artifacts`, `object_proportions`, `character_inconsistency`, `color_contrast`, `scene_repetition`, `empty_composition`, `unwanted_borders`, `missing_assets`, `aspect_ratio_mismatch`.
   - Generates multi-scene PNG Contact Sheet for human review.

---

## 2. Architecture & Design

- **Database (Additive Alembic Migration `0012_m10_4_visual_diversity_engine`)**:
  - New table `visual_creative_briefs` (persists Creative Director briefs, Creative Memory references, Look-Dev config, and `approval_status`).
  - Additive nullable columns on `visual_candidates`: `style_blueprint_id`, `generation_version`, `usage_rights_note`, `revision_note`, `asset_category`.
- **Backend Modules**:
  - `backend/app/models/visual_diversity.py` (`VisualCreativeBrief`)
  - `backend/app/schemas/visual_diversity.py` (all M10.4 request/response Pydantic v2 schemas)
  - `backend/app/services/visual_diversity_service.py`:
    - 8 full 13-field Style Blueprint definitions + seed/catalog
    - Creative Director Visual Brief generator + approval gate + Creative Memory retrieval
    - Improved Character Bible & Environment Bible CRUD (built cleanly atop `ProjectBible` with `spec_json`)
    - 15-shot Scene Composition Engine & Shot Diversity Report
    - Provider-abstracted Keyframe Candidate Engine (`LocalAssetProvider` renders genuinely different art-style candidate plates in Pillow for Flat Vector 2D vs 2.5D Cinematic Illustration vs Premium 3D Cartoon vs Anime/Infographic/Painterly/Photorealistic/Vlog; `ManualImageImportProvider` supports Google AI Studio / Google Flow manual handoff + import; `GoogleImageProvider` hard-blocked in `FREE_ONLY`)
    - Candidate Comparison & Diff Metrics + Approval Gate
    - 11-Point Automated Visual QA + Contact Sheet Generator
    - Multi-Style Diversity Showcase Composition Builder & Sequential Render (`720p` preview + `1080×1920` / `1920×1080` final)
  - `backend/app/api/v1/visual_diversity.py` mounted under `/api/v1/visual-engine/...`
- **Remotion Multi-Engine Renderers**:
  - Existing `FLAT_VECTOR_MV` (`FlatVectorSceneStage.tsx`) — used for **Scene A: Flat Vector Music Video**
  - New `LAYERED_2_5D` (`remotion/src/composition/visual_diversity/Layered25DSceneStage.tsx`) — genuine multi-plane 2.5D Cinematic Illustration / Painterly / Anime / Infographic / Photorealistic / Vlog layered parallax engine with independent moving sky, distant horizon, midground architecture, hero illustrated subject plane, foreground framing elements, atmospheric mist, volumetric sunbeams/lantern particles, selective 13-control Look-Dev filter & depth-aware camera movement!
  - New `PREMIUM_3D_CARTOON` (`remotion/src/composition/visual_diversity/Premium3DCartoonStage.tsx`) — dedicated Three.js studio-lit stylized 3D cartoon renderer with warm/cool 3-point PBR studio lighting, stylized 3D sculpted character (articulated limbs, expressive face, soft toon/clay shading), floating whimsical 3D workshop/city props, animated firefly/cloud lights, and smooth orbit/dolly/low-angle camera rigs (`dpr={1}`, `concurrency=1`, ANGLE + SwiftShader fallback for Intel UHD 730)!
  - Shared `LookDevLayer.tsx` applying the 13 Look-Dev parameters cleanly and style-selectively!
- **Frontend UI (Obsidian Suite 100% Vietnamese)**:
  - `frontend/src/components/visual_diversity/VisualDiversityStudioPanel.tsx` mounted as tab **`Chất Lượng & Đa Dạng Thị Giác (M10.4)`** inside `GenerationCenterPage.tsx`.

---

## 3. Performance Constraints (Intel UHD 730 · 16 GB RAM)

- Zero local diffusion models or multi-GB weights.
- Default preview resolution: `720p` (`720×1280` vertical or `1280×720` horizontal @ `15fps`).
- Final render resolution: `1080×1920` or `1920×1080` @ `30fps`, rendered sequentially.
- Three.js `PREMIUM_3D_CARTOON` scenes lock `dpr={1}`, `REMOTION_CONCURRENCY=1`, and auto-cleanup temp props/frames.

---

## 4. Tasks & Testing Plan

1. **M10.4.1**: Alembic migration `0012_m10_4_visual_diversity_engine`, `VisualCreativeBrief` model, and Pydantic schemas.
2. **M10.4.2**: Implement `visual_diversity_service.py` (8 styles, Creative Director Brief + approval, Character/Environment Bibles, 15-shot Diversity Report, Provider-abstracted Keyframe Candidates + Comparison + Approval Gate, 11-point Visual QA + Contact Sheet, Multi-Style Showcase builder/renderer) & API router `visual_diversity.py`.
3. **M10.4.3**: Build Remotion `LookDevLayer.tsx`, `Layered25DSceneStage.tsx` (true multi-plane 2.5D parallax), and `Premium3DCartoonStage.tsx` (studio-lit Three.js 3D cartoon), wire into `AIContentStudioVideo.tsx`.
4. **M10.4.4**: Build Vietnamese UI `VisualDiversityStudioPanel.tsx` & wire into `GenerationCenterPage.tsx`.
5. **M10.4.5**: Write `backend/tests/test_visual_diversity_m10_4.py`, run real 3-style E2E test (**Scene A: Flat Vector Music Video**, **Scene B: 2.5D Cinematic Illustration**, **Scene C: Premium 3D Cartoon**) with 3 keyframe candidates per scene, candidate comparison, approval gate, `720p` preview + `1080×1920 @ 30 FPS` real MP4 render, Contact Sheet, 11-point Visual QA, visual frame inspection via `read_file`, and full `run-tests.ps1` verification!
