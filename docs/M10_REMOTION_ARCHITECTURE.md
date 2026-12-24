# M10 — Remotion Video Production Engine Architecture

## 1. Audit Summary (M0–M9 Existing State)
- **Backend (`backend/`)**: Python 3.12, FastAPI, SQLAlchemy 2.x, SQLite WAL + FTS5, Alembic head `0007_google_flow_bridge`, 30 pytest tests (29 passed, 1 opt-in live Gemini smoke).
- **Frontend (`frontend/`)**: React `18.3.1`, TypeScript `5.7.2`, Vite `6.0.7`, Tailwind CSS `3.4.17`, Obsidian Suite 16/16 live routes.
- **Media & Video Pipelines**:
  - Local `FFmpeg 9.1` & `FFprobe 9.1` (`render_service.py`, `media_service.py`).
  - `GoogleFlowManualProvider` (primary Google AI Pro workflow), `GeminiVideoApiProvider` (opt-in Veo), `KlingVideoApiProvider` (pending credentials).
  - `GeminiTTSProvider` (`gemini-3.8-flash-tts`, `v1beta`, Vietnamese WAV verified live).
- **Windows Runtime Audit**:
  - Node.js `v22.24.0`, npm `10.9.9`.
  - Chrome installed at `C:\Program Files\Google\Chrome\Application\chrome.exe` (usable directly by `@remotion/renderer`).
  - Remotion `4.0.551` compatible with React `18.3.1`.
  - **License**: Remotion License (`SEE LICENSE IN LICENSE.md`) — free for individuals, personal projects, and companies with ≤3 employees; commercial license required for larger organizations. Fits AI Content Studio's single-user personal local Windows deployment.

## 2. Minimal-Impact Integration Design
- **Dedicated `remotion/` workspace package** (sibling to `backend/` and `frontend/`):
  - Isolates `@remotion/bundler`, `@remotion/renderer`, and headless Chrome rendering from `frontend/` Vite builds.
  - Pure React/SVG composition library in `remotion/src/composition/` (zero Node-only imports) is shared with `frontend/` via `@remotion/player` (`4.0.551`) so browser live preview matches final rendered MP4 frame-for-frame.
  - Bundles `@fontsource/be-vietnam-pro` and `@fontsource/source-code-pro` offline for crisp Vietnamese diacritics without external font network failures.
  - Local Node render script `remotion/scripts/render-video.mjs` starts a temporary localhost media server for local project assets (`storage/`) so `<OffthreadVideo>`, `<Img>`, and `<Audio>` load cleanly without `file://` CORS issues on Windows.
- **Zero Breaking Changes to M0–M9**:
  - Existing FFmpeg M7 renderer, Google Flow Bridge, Veo/Kling adapters, Storyboard, Visual Studio, Knowledge Base, and AI Film Studio remain 100% operational.
  - `GenerationCenterPage` adds a new **`Remotion Motion Studio (M10)`** tab alongside existing tabs.
  - `VideoLibraryPage` displays both `FFMPEG` and `REMOTION` renders seamlessly.

## 3. Production Modes (3 Modes)
1. `MOTION_GRAPHICS`: Programmatic 2D vector animation, multi-depth parallax backdrops, SVG character animations, kinetic typography, animated Vietnamese subtitles, transitions, and synchronized audio.
2. `CINEMATIC_AI`: Composites selected AI-generated video takes (Google Flow / Veo / Kling) under Remotion motion graphics, kinetic titles, lower-thirds, transitions, subtitles, and mixed audio.
3. `REAL_FOOTAGE`: Composites user-uploaded real video/image footage with Remotion motion graphics, kinetic typography, animated subtitles, and audio.

## 4. Safe Database Migration (`0008_m10_remotion_engine`)
- Add `motion_compositions` table (`project_id` unique FK, `production_mode`, `aspect_ratio`, `width`, `height`, `fps`, `composition_json`, `approval_status`, `version_no`, timestamps).
- Add additive columns to `render_outputs`: `render_engine` (default `'FFMPEG'`) and `production_mode` (default `'CINEMATIC_AI'`).
