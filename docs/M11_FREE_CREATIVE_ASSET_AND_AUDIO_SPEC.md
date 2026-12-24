# AI CONTENT STUDIO — FREE CREATIVE ASSET & VIETNAMESE AUDIO SPECIFICATION

**Status:** Active Enhancement Specification (Post-M11.1.1, Pre-M11.2)  
**Branch:** `feature/m11-target-video`  
**Policy:** Strict `FREE_ONLY` (`AUDIO_MODE=FREE_ONLY`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_PAID_API_CALLS=false`, `ENABLE_AUTO_BILLING=false`)  
**Target Hardware:** Windows 11 Pro · Intel UHD Graphics 730 (No NVIDIA GPU) · 16 GB RAM (observed ~80–85% baseline utilization)

---

## 1. Scope & Non-Breaking Architecture Principles

This enhancement adds a **Free Creative Asset Pipeline** (Manual External Image Import, Inkscape SVG & Krita Raster file-based handoff, Character Studio & Environment Studio integration, Image QA) and a **Free Local Vietnamese TTS & Voice Studio Pipeline** (KorvaTTS vs ZeroTTS CPU benchmark, isolated TTS sidecar worker, Audio editing/FFmpeg/Librosa/Audacity handoff, Audio QA, Remotion narration integration).

- **Additive Only:** Preserves all completed M0–M11.1.1 modules, APIs, database tables, and tests.
- **No Paid Calls:** Paid image, video, music, and cloud TTS providers remain strictly disabled (`PAID_DISABLED` / HTTP 403). Google AI Pro subscription is classified as `SUBSCRIPTION_INCLUDED` (manual web workflow), never confused with Gemini API free tier.
- **No Scraping / Automation:** External websites (Google Gemini / Google AI Studio, Adobe Firefly) are integrated strictly via prompt generation + copy + manual open + drag-and-drop import.
- **Hardware Safety:** No local diffusion or heavy PyTorch music models. Local CPU TTS runs ONLY via ONNX Runtime inside an **isolated subprocess sidecar**, never imported into the FastAPI main process, never loading two models simultaneously, with memory check, single-job lock, timeout, cancel, and temp file cleanup.

---

## 2. Provider Categories (Strict `FREE_ONLY`)

| Category | Description | Active Examples |
|---|---|---|
| `FREE_LOCAL` | Runs 100% locally at `$0` API cost | `LocalAssetProvider`, `InkscapeSVGHandoff`, `KritaRasterHandoff`, `KorvaTTSLocalProvider` (ONNX CPU), `ZeroTTSLocalProvider` (ONNX CPU), `ManualVoiceRecordingProvider`, `AudacityHandoff` |
| `FREE_WEB_MANUAL` | Human-in-the-loop manual prompt & import from external free web tools | `GoogleAIStudioManualImage`, `AdobeFireflyManualImage`, `ManualMusicProvider` |
| `SUBSCRIPTION_INCLUDED` | User's personal subscription web tools (manual handoff only, `$0` API billing) | `GoogleFlowManualProvider` (Google AI Pro), `GoogleGeminiWebManualImage` |
| `PAID_DISABLED` | Paid cloud APIs blocked in `FREE_ONLY` mode | `GeminiImageProvider`, `GoogleVeoVideoProvider`, `KlingVideoProvider`, `GeminiTTSProvider`, `Lyria`, `ElevenLabs`, `Mureka` |

---

## 3. Additive Database Schema (`0013_free_creative_asset_and_audio`)

Adds table `creative_assets` (SQLite-safe additive migration; zero modification to existing tables):

- `id` (UUID PK), `project_id` (FK → `projects.id`), `asset_id` (FK → `assets.id` CASCADE)
- `bible_id` (FK → `project_bibles.id` SET NULL), `scene_id` (FK → `scenes.id` SET NULL)
- `title` (String 255), `asset_role` (`CHARACTER` | `CHARACTER_SHEET` | `EXPRESSION` | `POSE` | `ENVIRONMENT_BG` | `ENVIRONMENT_MG` | `ENVIRONMENT_FG` | `OBJECT` | `PROP` | `ILLUSTRATION`)
- `asset_origin` (`IMPORTED_AI_IMAGE` | `PROGRAMMATIC_SVG` | `INKSCAPE_SVG` | `KRITA_RASTER` | `USER_UPLOAD` | `LOCAL_ASSET`) — explicitly distinguishes imported AI raster images from programmatic/editable SVGs.
- **Image Provider Metadata:**
  - `provider` (e.g. `google_ai_studio_manual`, `google_gemini_web_manual`, `adobe_firefly_manual`, `user_upload`, `local_asset`, `inkscape_svg`, `krita_raster`, `programmatic_svg`)
  - `model` (nullable string, only recorded when user/source provides it)
  - `source_url` (nullable string)
  - `original_prompt` (Text)
  - `reference_asset_ids_json` (JSON list of Asset IDs)
  - `creation_method` (`MANUAL` | `API` | `LOCAL`)
  - `license_note` (Text — user-editable note; NEVER assumes commercial license)
  - `commercial_usage_status` (`UNVERIFIED` | `PERSONAL_ONLY` | `ALLOWED_WITH_ATTRIBUTION` | `COMMERCIAL_VERIFIED` — defaults to `UNVERIFIED`, never auto-declared commercial)
  - `aspect_ratio` (String 32, e.g. `9:16`, `16:9`, `1:1`)
  - `width`, `height` (Int), `has_transparency` (Bool)
- **Character / Environment / SVG Extension Fields:**
  - `expression_tag` (nullable String 64, e.g. `NEUTRAL`, `HAPPY`, `EXPLAINING`, `SURPRISED`)
  - `pose_tag` (nullable String 64, e.g. `STANDING`, `POINTING`, `WALKING`, `INSPECTING`)
  - `lighting_variant` (`NEUTRAL` | `DAY` | `SUNSET` | `NIGHT`)
  - `svg_layers_json` (JSON list of detected SVG layer IDs/labels & editable colors)
  - `version_no` (Int, default 1)
  - `approval_status` (`DRAFT` | `APPROVED` | `REJECTED`)
  - `qa_report_json` (JSON Image QA summary)
  - `created_at`, `updated_at`

---

## 4. Module Breakdown (Ordered by User Development Priority)

### Priority 1 & 2 — Image Import Pipeline, Asset Metadata & Vector/Raster Tool Handoff
- **Router:** `/api/v1/creative-assets/*`
- **Prompt Builder:** Generates tailored copy-ready Vietnamese/English prompts for `Google Gemini / Google AI Studio`, `Adobe Firefly`, `Inkscape SVG`, and `Krita Raster` with aspect ratio, character bible consistency notes, and download/import guidance.
- **Drag-and-Drop Upload + Auto Inspection:** Accepts PNG, JPG, WEBP, SVG, KRA/PSD-exported PNG; extracts real width/height, aspect ratio, alpha transparency (`PIL.Image` alpha channel check), and SVG `<g>` layers + hex color palette via `xml.etree.ElementTree`.
- **Inkscape-Compatible SVG Workflow:**
  - Parse SVG layers (`id`, `inkscape:label`), edit shape fill/stroke hex colors safely without corrupting XML, save versioned SVG, export transparent PNG (`cairosvg` or Pillow/Inkscape CLI when installed, or Remotion/Chromium clean transparent rasterizer fallback — zero fake outputs).
- **Krita-Compatible Raster Handoff:**
  - Export clean transparent PNG working templates + import Krita-exported PNG/WEBP layers with preserved alpha channel and metadata.
- **Image QA Engine (6 Checks):** Resolution sufficiency, aspect ratio match, alpha transparency check (required for characters/props/foreground), missing file integrity, character consistency metadata check (reference linkage + bible binding), manual visual quality review gate.

### Priority 3 — Character Studio Integration
- Links `ProjectBible` (`bible_type="CHARACTER"`) with `creative_assets`:
  - Generate character prompt (portrait, turnaround reference sheet, expression sheet, pose variants).
  - Import character image or editable Inkscape SVG; clearly tag badge **`Ảnh AI nhập thủ công`** vs **`SVG lập trình / Inkscape`**.
  - Group assets by `CHARACTER_SHEET`, `EXPRESSION`, `POSE`; approve version; export transparent PNG.

### Priority 4 — KorvaTTS vs ZeroTTS CPU Benchmark
- **Script:** Real 10-sentence Vietnamese benchmark covering:
  1. Everyday speech
  2. Long-form narration
  3. Technical terminology
  4. Numbers and dates
  5. English technical code-switching terms
  6. Questions (rising/question intonation)
  7. Emotional narration
  8. Short punchy sentences
  9. Complex long sentences
  10. Natural pauses & punctuation
- **Measurements per provider (isolated subprocess per provider — NEVER loaded simultaneously):**
  - Real WAV files saved under `storage/benchmarks/vietnamese_tts/`
  - Model load time, per-sentence CPU inference time, Real-Time Factor (RTF = inference_sec / audio_sec)
  - Peak process RSS RAM (`psutil` / Windows `PROCESS_MEMORY_COUNTERS`)
  - Audio QA metrics (sample rate, peak dBFS, clipping, leading/trailing silence, RMS loudness, duration)
  - License verification (`KorvaTTS`: Apache-2.0; `ZeroTTS`: MIT)
  - Generated report: `docs/VIETNAMESE_TTS_BENCHMARK_REPORT.md` selecting `PRIMARY` and `OPTIONAL` honestly based on measured evidence.

### Priority 5 — Isolated Local TTS Sidecar Integration
- **Providers:** `KorvaTTSLocalProvider`, `ZeroTTSLocalProvider`, `ManualVoiceRecordingProvider` (narration ONLY — rejects any singing attempt).
- **Sidecar Runner (`backend/app/workers/tts_sidecar.py`):**
  - Invoked as an isolated child Python process (`subprocess.Popen`), completely outside FastAPI memory space.
  - Lazy model loading (loads only when a synthesis job starts, exits/frees RAM after idle or job completion when system RAM > 80%).
  - Single-job lock (`threading.Lock` + active process registry) so only 1 TTS synthesis runs at a time.
  - Pre-flight RAM check (`GlobalMemoryStatusEx`), configurable timeout, explicit Cancel endpoint (`POST /api/v1/voice-studio/jobs/{job_id}/cancel`), health check (`GET /api/v1/voice-studio/health`), WAV output, guaranteed temp cleanup.
  - Explicit anti-impersonation guard: no unauthorized real-person voice cloning.

### Priority 6 & 7 — Voice Studio UI, Audio Production & Audio QA
- **Router:** `/api/v1/voice-studio/*`
- **Voice Studio Features:**
  - Provider & voice picker (based on benchmarked PRIMARY / OPTIONAL local CPU providers + browser microphone recording + WAV/MP3 import).
  - Sentence-level script editor & per-sentence or full-track WAV synthesis.
  - Audio post-processing via FFmpeg + Librosa: trim (`start_ms`/`end_ms`), loudness normalization (`loudnorm` EBU R128 `-16 LUFS`), optional gentle denoise (`highpass` + `afftdn`), music ducking, SFX mixing, Audacity external file-handoff export/re-import.
- **Audio QA Engine (7 Checks):** Sample rate (`>= 22050 Hz`), peak level (`dBFS`), clipping sample detection, excessive silence ratio/head-tail silence, integrated loudness / RMS estimate, duration check, human pronunciation review status.

### Priority 8 — Environment Studio Integration
- Links `ProjectBible` (`bible_type="LOCATION"`) with layered environment assets:
  - Separate `ENVIRONMENT_BG` (Background), `ENVIRONMENT_MG` (Midground), `ENVIRONMENT_FG` (Foreground) slots.
  - Lighting variants: `DAY`, `SUNSET`, `NIGHT` with prompt helper.
  - Aspect ratio tagging (`9:16`, `16:9`, `1:1`).
  - Free local background removal workflow (color-key / edge-flood transparency tool using Pillow/NumPy for flat/solid-backdrop assets — lightweight, zero heavy GPU/ONNX segmentation download unless explicitly feasible) + Krita/Inkscape manual matte handoff.
  - Approval gate before binding an environment background to a scene.

---

## 5. Acceptance Criteria Checklist

1. Generate an image prompt (Gemini / AI Studio / Firefly) with copy + website link + import instructions.
2. Import external/local image via drag-and-drop with full Image Provider Metadata (`commercial_usage_status=UNVERIFIED` by default).
3. Save to Creative Asset Library, inspect via Image QA, and use in Character Studio (with clear AI-image vs SVG distinction, reference sheet/expressions/poses, SVG color editing & transparent PNG export) and Environment Studio (BG/MG/FG + Day/Sunset/Night + approval).
4. Benchmark `KorvaTTS` and `ZeroTTS` on 10 Vietnamese sentences locally on CPU; produce real WAVs + report.
5. Select primary Vietnamese TTS voice, synthesize real local WAV via isolated sidecar with Audio QA, trim/normalize/preview in Voice Studio UI.
6. Attach the real Vietnamese narration WAV to a Remotion project and render a verified `1080×1920 @ 30 FPS` MP4 video with Vietnamese voiceover and subtitles (`0 USD` paid API calls, zero regressions on M0–M11.1.1).
