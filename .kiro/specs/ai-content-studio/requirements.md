# AI Content Studio — Requirements Specification (M0–M9)

## 1. System Overview
Local Windows single-user web application (`FastAPI` + `SQLite` + `React/TypeScript/Vite/Tailwind` + `FFmpeg` + persistent Python worker) following the Obsidian Suite design system and 100% Vietnamese UI.

## 2. Milestone M0 — Foundation & Application Shell
### Functional Requirements
- **REQ-M0-01**: Backend FastAPI service with `/health` endpoint reporting DB connectivity, storage root readiness, worker heartbeat/queue status, FFmpeg detection, and configured AI providers.
- **REQ-M0-02**: SQLite database in `WAL` mode with `PRAGMA foreign_keys=ON` managed via Alembic migrations.
- **REQ-M0-03**: Relocatable local storage directory (`storage/projects/`, `storage/reference-library/`, `storage/backups/`).
- **REQ-M0-04**: Persistent DB-backed job queue (`generation_jobs`, `job_events`) and standalone worker process skeleton (`python -m app.worker.runner`) capable of claiming, executing, and surviving restarts.
- **REQ-M0-05**: React + TypeScript + Tailwind frontend implementing Obsidian Suite design tokens (`#101216`, `#15191F`, `#1B2028`, `#232A34`, `#303846`, `#F3F5F8`, `#9AA4B2`, `#8B7CFF`, `#55B8C8`, `#47C992`, Mulish / Instrument Sans / Source Code Pro, 240px sidebar, 56px topbar).
- **REQ-M0-06**: Full routing for all 16 Stitch screens:
  1. `/` (`dashboard` — Tổng quan)
  2. `/knowledge-studio` (Studio kiến thức)
  3. `/ai-film-studio` (Studio phim AI)
  4. `/projects` (Dự án)
  5. `/storyboard-studio` (Studio phân cảnh)
  6. `/visual-studio` (Studio hình ảnh)
  7. `/generation-center` (Trung tâm tạo nội dung)
  8. `/video-library` (Thư viện video)
  9. `/video-reference-lab` (Phòng lab phân tích video tham khảo)
  10. `/video-analysis-report` (Báo cáo phân tích video)
  11. `/creative-knowledge-base` (Kho kiến thức sáng tạo)
  12. `/knowledge-detail` (Chi tiết kiến thức)
  13. `/create-from-learned-knowledge` (Tạo nội dung từ kiến thức đã học)
  14. `/ai-providers` (Nhà cung cấp AI)
  15. `/usage-costs` (Mức sử dụng & chi phí)
  16. `/settings` (Cài đặt)
- **REQ-M0-07**: Unimplemented milestone pages render an authentic Obsidian Suite layout with an explicit Vietnamese empty / "Chưa triển khai ở milestone này" state and zero fake data or dummy buttons.
- **REQ-M0-08**: Windows PowerShell setup/start/test scripts and comprehensive README.

## 3. Milestone M1 — Knowledge Studio (Topic -> Structured Script)
### Functional Requirements
- **REQ-M1-01 (Project CRUD)**: Create, list, filter, inspect, update, and soft-delete `KNOWLEDGE` projects persisted in SQLite (`projects`, `creative_briefs`).
- **REQ-M1-02 (Content Configuration)**: Configure `topic`, `category`, `target_audience`, `platform` (`YOUTUBE`, `TIKTOK`, `SHORTS`, `PODCAST`, `OTHER`), `aspect_ratio`, `target_duration_sec`, `language`, `tone`, `narration_style`, `visual_style`, `content_mode` (`KNOWLEDGE_BASED`, `PERSONAL_EXPERIENCE`, `CREATIVE_STORYTELLING`), and `additional_instructions`.
- **REQ-M1-03 (Real Gemini Generation)**: Call real Google Gemini API via official `google-genai` SDK (`TextGenerationProvider` adapter) to produce validated Pydantic structured output:
  - `content_brief` (summary, objective, target audience fit)
  - `main_message`
  - `hook`
  - `outline` (ordered points)
  - `narration_sections` (ordered chapters: title, role/type, time_range, narration_text, visual_suggestion, word_count)
  - `cta`
  - `key_takeaways`
  - `research_sources` (explicitly marked `UNVERIFIED_MODEL_KNOWLEDGE` or user-provided; never fabricated URLs)
  - `fact_check_warnings` (claims requiring human verification + explicit limitation note when live web search grounding is unavailable)
- **REQ-M1-04 (Script Editor & Versioning)**:
  - Inline editing of script sections (add, edit, reorder, delete).
  - Targeted AI actions via Gemini: rewrite selected section, regenerate hook, regenerate ending/CTA, shorten section, expand section.
  - Explicit "Lưu phiên bản" (Save draft version) creating immutable `ScriptVersion` snapshots (`v1`, `v2`, ...).
  - Version history selector and side-by-side / diff comparison between versions.
  - Approval workflow (`POST /api/v1/projects/{id}/approve-script`) transitioning project `SCRIPT_REVIEW -> SCRIPT_APPROVED` and recording an `Approval` entry.
- **REQ-M1-05 (Research Sources Management)**: Allow user to manually add reference notes, links, or document excerpts (`ResearchSource`) to a project so Gemini incorporates real user-provided sources into generation.
- **REQ-M1-06 (Job & Usage Persistence)**: Every AI generation creates a `GenerationJob` record (with status, model, prompt/input metadata, timing, error) and a `UsageLedger` record with actual token counts returned by Gemini `usage_metadata` (and `Chưa xác định` for cost when pricing is unconfigured).
- **REQ-M1-07 (Provider Config & Missing Key Handling)**:
  - API keys stored only on backend (`.env` / server environment).
  - `/ai-providers` and `/settings` display real provider status (`Đã cấu hình` / `Chưa cấu hình`), let user configure preferred model ID (no hardcoded obsolete model), and test live Gemini connectivity.
  - Missing `GEMINI_API_KEY` returns clear error with step-by-step setup instructions; never generates fake AI scripts.

## 4. Future Milestones (Roadmap Summary)
- **M2**: Video Reference Lab (upload-first FFprobe/FFmpeg extraction, Gemini multimodal analysis, timestamped timeline & confidence report).
- **M3**: Creative Knowledge Base (approve insights, `CreativeTechnique`, `StyleCollection`, SQLite FTS5 search, provenance).
- **M4**: Create Content from Learned Knowledge (FTS5 retrieval + originality guard + technique attribution).
- **M5**: Storyboard Studio & Visual Studio (scene breakdown, Character/Location/Visual Bible, real image generation candidates).
- **M6**: Video Generation Adapters (verified Veo/Kling) + multi-take review + Google Flow manual handoff/import.
- **M7**: Audio Production (verified Vietnamese TTS), SRT/ASS subtitles, FFmpeg timeline rendering.
- **M8**: AI Film Studio (Story Bible, multi-scene consistency, continuity warnings).
- **M9**: Backup/restore, diagnostics, packaging, full regression verification.
