# M10 Extension — Antigravity AI Filmmaking Pipeline (Three.js + Remotion + Open-Source Video Skills)

## 1. Existing Architecture Audit (M0–M10 + Free-Only Audio)

AI Content Studio currently runs locally on Windows with:
- **Backend**: FastAPI + SQLAlchemy 2.x + Alembic (head `0009_audio_singing_narration`) + SQLite WAL + persistent worker + FFmpeg/FFprobe 9.1 + Librosa 1.0.1.
- **Frontend**: React 18.3 + TypeScript + Vite 6 + Tailwind CSS (100% Vietnamese **Obsidian Suite** design system, 16 Stitch routes) + `@remotion/player@4.0.551`.
- **Video Engine (`remotion/`)**: Isolated Remotion `4.0.551` package with offline Vietnamese fonts (`@fontsource/be-vietnam-pro`, `@fontsource/source-code-pro`), 2D SVG vector scenes, 8 Music/Karaoke components, and Windows headless Chromium render script (`remotion/scripts/render-video.mjs`).
- **Audio Policy**: Strict `FREE_ONLY` default (`AUDIO_MODE=FREE_ONLY`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_PAID_API_CALLS=false`, `ENABLE_AUTO_BILLING=false`), supporting MP3/WAV import, browser mic recording, Librosa DSP analysis, and optional opt-in TTS.
- **Verified Local Hardware**:
  - **GPU**: `Intel(R) UHD Graphics 730` (~2 GB shared VRAM, Driver `32.0.101.7085`) — **No NVIDIA GPU / No CUDA**.
  - **RAM**: 16 GB system memory.
  - **OS**: Windows 10/11 64-bit, Python 3.12.10, Node.js 22 LTS, Google Chrome installed.

## 2. Requirements

1. **Reference Intelligence (`VIDEO.md`)**: Extend M2 Video Reference Lab to generate structured, evidence-backed `VIDEO.md` per analyzed reference video (overview, shot-by-shot breakdown with timestamps, composition, subject, camera angle/movement, lighting, color, motion, editing, sound, creative techniques). Never claim evidence not present in the source.
2. **Creative Memory (`STYLE_BLUEPRINT.md`)**: Group one or more reference videos / Style Collections into versioned, editable, user-approved `STYLE_BLUEPRINT.md` + structured JSON covering 12 filmmaking dimensions (art direction, visual identity, color palette, lighting, character design principles, environment style, camera language, movement style, editing pace, typography, sound design, transition techniques). Retrieved via RAG into AI Director (zero fine-tuning).
3. **AI Director & Shot Planning**: Extend Storyboard Studio with Shot Director parameters (`camera_angle`, `camera_movement`, `lens_fov`, `lighting_mood`, `depth_layers`, `transition_in`, `renderer_engine`) and reusable **Character Bible** + **Environment Library** presets across projects.
4. **Three.js + Remotion 2D-in-3D Engine**: Integrate `three`, `@react-three/fiber@8.17.10` (React 18 compatible), and `@remotion/three@4.0.551` with 12 reusable components:
   - `AnimatedCharacter`, `CharacterController`, `3DEnvironment`, `AnimatedCamera`, `CameraRig`, `ParallaxLayer`, `AnimatedBackground`, `AnimatedProps`, `LightingController`, `PostProcessing`, `SceneTransition`, `AnimatedTypography`.
   - Driven 100% by structured project/storyboard JSON (not hardcoded to one video).
5. **Voice, Audio & Caption Engine**:
   - Support importing `voice.mp3` / `WAV` without forcing paid TTS, while preserving existing TTS & Free-Only audio features.
   - Generate `words.json` (with honest timing provenance: `PROVIDER_SYNCED`, `AUDIO_ANALYSIS_DRAFT`, `USER_EDITED` — never fabricating exact word timestamps from BPM alone) and `captions.ass` (Vietnamese Unicode, 1–3 words per group OR sentence mode, highlighted keywords, multiple presets).
   - Proofread captions before render; export BOTH **Clean Master MP4 (no subtitles)** and **Captioned Final MP4**.
6. **Hardware-Optimized Rendering & Render QA Report**:
   - Presets: Low-Res Preview (`540×960`, 24 FPS), TikTok Vertical (`1080×1920`, 30 FPS — default), YouTube (`1920×1080`, 30 FPS), High-Quality Vertical (`1440×2560`, 30 FPS — unlocked/gated with Intel UHD 730 warning).
   - Sequential Three.js rendering (`concurrency=1` for 3D WebGL scenes), Windows ANGLE (`--gl=angle`) with automatic SwiftShader fallback, zero CUDA assumptions, automatic temp cleanup.
   - Automated Render QA Report checking composition, camera movement, character consistency, scene continuity, caption clipping, audio sync, render errors, and missing assets.

## 3. Architecture & Additive Database Design (`0010_filmmaking_pipeline`)

All changes are strictly additive — zero existing tables or columns are dropped:
- `video_analyses`: add `video_md_content` (`Text`), `shot_breakdown_json` (`JSON`).
- `scenes`: add `shot_plan_json` (`JSON`).
- `project_bibles`: add `is_reusable_library` (`Boolean`, default `False`), `spec_json` (`JSON`).
- New table `style_blueprints`: `id`, `collection_id` (nullable FK), `title`, `version_no`, `approval_status`, `blueprint_json`, `markdown_content`, `versions_history_json`, `source_reference_ids_json`, `created_at`, `updated_at`.
- New table `caption_tracks`: `id`, `project_id` (FK), `title`, `preset`, `grouping_mode`, `timing_source`, `words_json`, `ass_content`, `proofread_status`, `words_asset_id`, `ass_asset_id`, `created_at`, `updated_at`.
- `render_outputs`: add `caption_variant` (`CLEAN_MASTER` | `CAPTIONED_FINAL` | `STANDARD`), `qa_report_json` (`JSON`).

## 4. Open-Source Repository Assessment Summary

See full license & attribution matrix in [THIRD_PARTY_LICENSES_MANIFEST.md](THIRD_PARTY_LICENSES_MANIFEST.md):
- **`mromidev/claude-animated-shorts` (MIT code; style frames study-only)**: Primary architectural inspiration for 2D-characters-in-3D-world using Three.js + Remotion, painted worlds, camera glides, audio ducking, and frame QA. Adapted cleanly into TypeScript/React components; zero reference frames copied.
- **`CloudAI-X/threejs-skills` (MIT)**: Reference for modern Three.js API hygiene (avoiding deprecated r160 patterns, proper resource disposal, clean lighting/camera setups). Adapted to installed `three@0.172.0` + `@react-three/fiber@8.17.10` + React 18.
- **`bradautomates/claude-video` (MIT)**: Optional agent skill for frame/transcript extraction; our M2 FFmpeg/FFprobe pipeline already runs natively on Windows without external CLI conflicts.
- **`JuneYaooo/rea-video` (Apache-2.0)**: Inspiration for shot-by-shot reverse engineering and the open `VIDEO.md` output specification; compatible with Antigravity (`npx skills add JuneYaooo/rea-video -g -a antigravity -y`) as an optional external skill, while AI Content Studio now generates structured `VIDEO.md` natively in M2.
- **`AustinZ21/cinematic-skills` (MIT)**: Camera language, shot planning (`shot-director`), and depth parallax patterns adapted natively into Storyboard Studio (`shot_plan_json`).
- **`anthropics/skills` (`webapp-testing`, Apache-2.0)**: Optional Playwright testing skill; not a runtime dependency of the video production engine.

## 5. Hardware & Performance Risks (Intel UHD Graphics 730 · 16 GB RAM)

| Risk | Mitigation Implemented |
|---|---|
| Multiple Chrome WebGL contexts crash Intel UHD 730 (2 GB shared VRAM) | Auto-detect `has3DScenes` in `render-video.mjs` and force `concurrency=1` + sequential lock for Three.js renders |
| Heavy multi-pass WebGL post-processing (`EffectComposer`/SSAO/SSR) stalls integrated GPU | Lightweight single-pass Three.js lighting (hemisphere + directional + rim + exponential fog + volumetric light cones) combined with GPU-friendly CSS/Canvas cinematic color grade & vignette in `PostProcessing.tsx` |
| Unverified 1440×2560 renders causing OOM | Default to `540×960` Low-Res Preview first, then `1080×1920 @ 30 FPS`; gate `1440×2560` behind explicit performance warning |
| ANGLE vs SwiftShader WebGL driver variance on Windows | Use `chromiumOptions: { gl: 'angle' }` (Windows Direct3D11) with automatic retry on `swiftshader` if WebGL context fails |
| Leftover render temp files filling local disk | Automatic cleanup of per-render temp JSON/SRT/ASS intermediates in `finally` block |

## 6. Acceptance Criteria

1. Migration `0010_filmmaking_pipeline` upgrades cleanly with zero data loss to M0–M9/M10/Audio tables.
2. Reference videos produce evidence-backed `VIDEO.md` without hallucinating missing metadata.
3. Creative Collections produce versioned, editable, approved `STYLE_BLUEPRINT.md` + structured JSON retrieved by AI Director.
4. Storyboard Studio supports Shot Planning (`shot_plan_json`) and reusable Character Bible + Environment Library presets.
5. Caption Engine produces `words.json` (with honest provenance), `captions.ass` (Vietnamese Unicode, 1–3 word groups & sentence mode, keyword highlights), proofread workflow, and renders both **Clean Master MP4** and **Captioned Final MP4** + **Render QA Report**.
6. Three.js + Remotion renders a real end-to-end 2D-in-3D vertical video (*"Hành trình của lập trình viên trẻ xuyên qua thành phố tương lai"*) on this Windows Intel UHD 730 machine, producing Low-Res Preview, Clean Master MP4, Captioned MP4, `STYLE_BLUEPRINT.md`, `words.json`, `captions.ass`, and `RENDER_REPORT.md` verified by FFprobe and visual frame inspection.
