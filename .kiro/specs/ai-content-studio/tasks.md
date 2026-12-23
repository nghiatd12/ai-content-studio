# AI Content Studio — Implementation Tasks

## M0 — Foundation + Design System + 16-Screen App Shell
- [x] M0.1 Inspect workspace, design assets, and local Windows runtimes (Python 3.12, Node.js 22 LTS).
- [x] M0.2 Create Steering documents (`.kiro/steering/*.md`) and Specs (`.kiro/specs/ai-content-studio/*.md`) plus IDE-independent mirrors in `docs/`.
- [x] M0.3 Initialize backend structure (`FastAPI`, `Pydantic v2`, `SQLAlchemy 2.x`, `Alembic`, SQLite WAL, logging with secret redaction, local storage helper).
- [x] M0.4 Create initial Alembic migration for core M0/M1 schema (`projects`, `creative_briefs`, `research_sources`, `scripts`, `script_versions`, `approvals`, `generation_jobs`, `job_events`, `provider_configs`, `usage_ledger`, `app_settings`).
- [x] M0.5 Implement `/health`, `/api/v1/health`, `/api/v1/dashboard`, `/api/v1/settings`, `/api/v1/providers`, `/api/v1/jobs`, `/api/v1/usage/*` endpoints and persistent DB worker skeleton.
- [x] M0.6 Initialize frontend (`React + TypeScript + Vite + Tailwind CSS`) with exact Obsidian Suite tokens, fonts (`Mulish`, `Instrument Sans`, `Source Code Pro`, `Material Symbols Outlined`), and reusable primitives.
- [x] M0.7 Implement Obsidian Suite App Shell (fixed 240px sidebar with 4 Vietnamese groups, 56px topbar with breadcrumb/search/live backend status pill, responsive layout) and all 16 routes with honest empty / "Chưa triển khai" states for M2–M8 pages.
- [x] M0.8 Create Windows PowerShell setup/start/stop/test scripts.

## M1 — Knowledge Studio (Topic -> Real Gemini Script -> Versioning -> Approval)
- [x] M1.1 Implement provider abstraction interfaces (`TextGenerationProvider`, `ResearchProvider`, `ImageGenerationProvider`, `VideoGenerationProvider`, `AudioGenerationProvider`, `TranscriptionProvider`) and real `GeminiTextProvider` using `google-genai` SDK.
- [x] M1.2 Implement `ProjectService`, `KnowledgeScriptService`, `UsageService`, and `ProviderService` with strict state transition validation and real token usage tracking.
- [x] M1.3 Implement M1 API routes (`/projects`, `/projects/{id}/sources`, `/projects/{id}/generate-script`, `/projects/{id}/script`, `/projects/{id}/script/versions`, `/projects/{id}/script/rewrite-section`, `/projects/{id}/approve-script`).
- [x] M1.4 Implement interactive Knowledge Studio UI (`/knowledge-studio`): project switcher/creation modal, full configuration form (topic, audience, platform, duration, content mode, tone, narration/visual style, instructions), real Gemini generation with clear error/missing-key guidance, structured brief & outline view, inline section editor, AI section actions (rewrite, regenerate hook/ending, shorten/expand), version history & version comparison diff, approval workflow, and research sources panel with fact-check warnings.
- [x] M1.5 Wire real DB-backed views for `Dashboard` (`/`), `Projects` (`/projects`), `AI Providers` (`/ai-providers`), `Generation Center` (`/generation-center`), `Usage & Costs` (`/usage-costs`), and `Settings` (`/settings`) with zero hardcoded fake data.
- [x] M1.6 Write backend unit/integration/mocked-provider tests (`pytest`), run Alembic migration test, run frontend TypeScript check & production build.
- [x] M1.7 Run live local servers, perform screenshot QA at 1440×900 against Stitch references, fix layout defects, and update `README.md`.

## M2 — Video Reference Lab (Upload-first, FFprobe/FFmpeg, Gemini Multimodal, Report & Timeline)
- [x] M2.1 Install FFmpeg & FFprobe (v9.1) in user-space PATH and auto-detect in backend + PowerShell scripts.
- [x] M2.2 Add Alembic migration `0002_m2_reference_lab` (`assets`, `reference_videos`, `video_transcripts`, `transcript_segments`, `keyframes`, `video_analyses`, `video_analysis_segments`, `creative_insights`).
- [x] M2.3 Implement FFprobe validation, thumbnail generation, audio extraction, FFmpeg scene-change keyframe sampling, and SRT/VTT transcript parser.
- [x] M2.4 Implement official TikTok/YouTube oEmbed metadata ingest (`NEEDS_MEDIA_UPLOAD` honest state, zero scraping).
- [x] M2.5 Implement `GeminiVideoAnalysisProvider` (`google-genai` Files API upload, `ACTIVE` state polling with cancellation support, structured Pydantic report, automatic remote file cleanup) and persistent worker pipeline.
- [x] M2.6 Implement `/api/v1/references/*` and `/api/v1/assets/{id}` endpoints with video range streaming.
- [x] M2.7 Build Obsidian Suite `VideoReferenceLabPage` and `VideoAnalysisReportPage` with upload-first UI, 7 module checkboxes, live stage polling, cancel/retry, proportional timeline with video seek, confidence badges, and insight approval selection.
- [x] M2.8 Write M2 tests with real FFmpeg synthetic MP4 fixture and run full test + build + visual QA.

## M3 — Creative Knowledge Base (SQLite FTS5, Techniques, Style Collections & Provenance)
- [x] M3.1 Add Alembic migration `0003_m3_creative_knowledge_base` (`creative_techniques`, `style_collections`, `style_collection_techniques`, `style_sources`, plus SQLite FTS5 virtual tables `creative_techniques_fts` & `style_collections_fts`).
- [x] M3.2 Implement `kb_service.py` with Vietnamese diacritic-folding FTS5 search (including `đ/Đ`), full CRUD, merge, split, archive, tags, ratings, provenance enforcement, and M2-to-M3 `save_insights_to_knowledge`.
- [x] M3.3 Implement `/api/v1/knowledge/*` REST endpoints.
- [x] M3.4 Build Obsidian Suite `CreativeKnowledgeBasePage` (11 Vietnamese categories, FTS5 search, Style Collections & Techniques views, edit/merge/split/archive) and `KnowledgeDetailPage` (6 DNA cards, example scenes, prompt copy, source videos).
- [x] M3.5 Wire M2 `VideoAnalysisReportPage` "Lưu vào kho kiến thức sáng tạo" drawer (strictly user-approved insights only).
- [x] M3.6 Write M3 backend tests (M2->M3 provenance, FTS5 Vietnamese search, merge/split/archive) and run full test + build + visual QA.

## M4 — Apply Learned Knowledge (RAG Retrieval, Originality Guard & Attribution)
- [x] M4.1 Add Alembic migration `0004_m4_style_applications` (`content_style_applications`).
- [x] M4.2 Implement `knowledge_apply_service.py`: Knowledge Retriever (selected styles + individual techniques + SQLite FTS5 topic matching ranked by application mode), server-side 6-gram Originality Guard against source video transcripts, and Gemini structured generation (`StructuredKnowledgeAppliedOutput`).
- [x] M4.3 Implement `/api/v1/knowledge/retrieve-preview`, `/api/v1/knowledge/apply-to-project`, and `/api/v1/knowledge/projects/{id}/applications`.
- [x] M4.4 Build Obsidian Suite `CreateFromLearnedKnowledgePage` (3-step workflow, multi-style/technique picker, 6 application modes, live RAG context preview, originality strictness control, attribution report, storyboard proposal preview, jump-to-Knowledge Studio).
- [x] M4.5 Display applied knowledge attribution card inside `KnowledgeStudioPage`.
- [x] M4.6 Write M4 backend tests (E2E M2->M3->M4 + Originality Guard) and run full test + build + visual QA.

## M5 — Storyboard Studio & Visual Studio
- [x] M5.1 Add Alembic migration `0005_m5_storyboard_visual` (`storyboards`, `storyboard_versions`, `scenes`, `project_bibles`, `visual_candidates`).
- [x] M5.2 Implement `GeminiImageProvider` using verified official `google-genai` SDK (`generate_content` with `response_modalities=["IMAGE"]`, `types.ImageConfig`, PIL reference image inputs, bounded 1–4 candidate generation, configurable `GEMINI_IMAGE_MODEL`), wire into registry + `/ai-providers` test endpoint.
- [x] M5.3 Implement `storyboard_service.py`: script-to-storyboard structured AI generation, add/edit/delete/reorder/split/merge scenes, strict approved-scene lock protection against overwrite/regeneration, version snapshots & restore, Character/Location/Visual Bible CRUD + local reference image upload, Visual Studio multi-candidate generation with explicit confirmation + `UsageLedger(capability="IMAGE")`, candidate select/favorite/reject/attach-to-scene & visual approval.
- [x] M5.4 Implement `/api/v1/projects/{id}/storyboard/*`, `/bibles/*`, and `/visuals/*` REST endpoints.
- [x] M5.5 Build Obsidian Suite `StoryboardStudioPage` (2-col visual scene grid, sequence timeline strip, sticky Scene Inspector with lock protection, version history restore, collapsible Bible drawer) and `VisualStudioPage` (preview & 2-up compare canvas, candidate strip, reference gallery, confirmation-gated config panel, real generation history).
- [x] M5.6 Write M5 backend tests (`test_storyboard_visual_m5.py`) and run full Alembic + pytest + tsc + Vite build + live visual QA.

## M6 — Video Generation & Google Flow Manual Handoff
- [x] M6.1 Add `video_takes` table in Alembic migration `0006_m6_m7_m8_m9_production_suite`.
- [x] M6.2 Implement `GoogleVeoVideoProvider` (`google-genai` `generate_videos` + long-running operation polling) and `KlingVideoProvider` (`PENDING_CREDENTIALS` until configured) with explicit capability matrix (zero fake controls).
- [x] M6.3 Implement `video_take_service.py`: quota/budget/in-flight preflight, safe retry guard against blind re-billing, multi-take generation/selection/favorite/reject, and Google Flow Manual Handoff ZIP export + MP4 import.
- [x] M6.4 Build M6 Video Takes & Flow Handoff workspace inside `GenerationCenterPage`.

## M7 — Audio Production, Subtitles & FFmpeg Rendering
- [x] M7.1 Add `audio_tracks`, `subtitle_tracks`, and `render_outputs` tables in migration `0006`.
- [x] M7.2 Implement `GeminiTTSProvider` (`google-genai` `response_modalities=["AUDIO"]` + automatic RIFF WAV wrapping + multi-speaker support) with verified Gemini voice list.
- [x] M7.3 Implement `render_service.py`: TTS synthesis, royalty-free audio upload with rights notes, auto/manual SRT subtitles, honest render estimate with upscale detection, and real FFmpeg timeline render (video + voice + ducked music + apad A/V sync + subtitles + FFprobe verification).
- [x] M7.4 Build M7 Audio/Subtitles/Render tab in `GenerationCenterPage` and full Obsidian Suite `VideoLibraryPage` (`/video-library`).

## M8 — AI Film Studio
- [x] M8.1 Add `film_story_bibles` and `continuity_issues` tables in migration `0006`.
- [x] M8.2 Implement `film_service.py`: AI Film project creation, Story Bible CRUD/approval, Gemini structured multi-scene screenplay + character/location generator, and Continuity Checker with issue resolution.
- [x] M8.3 Build full Obsidian Suite `AiFilmStudioPage` (`/ai-film-studio`) completing 16/16 live Stitch routes.

## M9 — Quality, Backup, Diagnostics & Windows Packaging
- [x] M9.1 Implement `backup_service.py`: online SQLite backup API + media ZIP archive with SHA-256 `manifest.json`, verify integrity, confirmation-gated restore, temp cleanup, and secret-redacted diagnostics.
- [x] M9.2 Harden Windows `scripts/start-local.ps1` (automatic port-conflict resolution, health-check wait, PID tracking, zero admin) + `scripts/stop-local.ps1` + `docs/WINDOWS_PACKAGING_EVALUATION.md`.
- [x] M9.3 Upgrade `SettingsPage` with Backup/Verify/Restore, Temp Cleanup, and System Diagnostics UI.
- [x] M9.4 Write comprehensive M6–M9 integration tests (`test_m6_m7_m8_m9_production.py`), run full regression test suite, frontend typecheck/build, and live E2E browser QA across all new screens.

## Feature Update — Google Flow Bridge (Google AI Pro Primary Workflow)
- [x] FB.1 Add Alembic migration `0007_google_flow_bridge` (`video_takes.billing_source`, `video_takes.approval_locked`, `video_takes.reference_asset_ids_json`, `usage_ledger.billing_source`).
- [x] FB.2 Implement `GoogleFlowManualProvider` (`https://labs.google/fx/tools/flow`, human-in-the-loop, zero browser automation / cookie injection) as primary default video strategy alongside opt-in `GeminiVideoApiProvider` and `KlingVideoApiProvider`.
- [x] FB.3 Implement `google_flow_bridge.py`: per-scene & full-project Flow Generation Package ZIP export (prompts, image refs, character Bible refs, aspect ratio, duration, model recommendation), multi-clip MP4 batch import with scene auto-matching & FFprobe metadata, approved-take overwrite/delete lock protection, and adaptive Google Takeout / Flow ZIP archive importer with transparent unrecognized-file reporting.
- [x] FB.4 Implement 3-way cost separation (`SUBSCRIPTION_CREDITS` / `API_BILLING` / `EXTERNAL_PAID_CREDITS`) in `system_service.py` and Settings video strategy guards (`prefer_google_flow_subscription=True`, `enable_paid_video_api=False` by default — zero silent fallback to paid billing APIs).
- [x] FB.5 Build Obsidian Suite `GoogleFlowBridgePanel` as primary tab in `GenerationCenterPage`, update `UsageCostsPage`, `SettingsPage`, `StoryboardStudioPage`, and `VisualStudioPage`.
- [x] FB.6 Write automated tests (`test_google_flow_bridge.py`), run full Alembic + pytest + tsc + Vite build, and complete isolated live E2E browser QA (Storyboard -> Export Flow Package -> Batch Import MP4 -> Lock Approved Take -> Takeout ZIP Import -> FFmpeg Render -> Cost Separation).
