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

## M10 — Remotion Video Production Engine
- [x] M10.1 Audit M0–M9 architecture, Windows Node/Chrome/FFmpeg runtimes, and Remotion v4 license terms (`docs/M10_REMOTION_ARCHITECTURE.md`).
- [x] M10.2 Add safe additive Alembic migration `0008_m10_remotion_engine` (`motion_compositions` table + `render_outputs.render_engine` & `production_mode`).
- [x] M10.3 Create isolated `remotion/` workspace package (`remotion@4.0.551`, `@remotion/renderer`, `@remotion/bundler`, `@remotion/transitions`, offline Vietnamese `@fontsource/be-vietnam-pro` + `@fontsource/source-code-pro`) with reusable 2D vector animation, parallax, character, train, kinetic typography, subtitle, footage compositor, and Windows headless MP4 render script (`remotion/scripts/render-video.mjs`).
- [x] M10.4 Implement backend Remotion schemas, AI Motion Planner (`POST /remotion/generate-config`), scene-level CRUD, real footage upload (`REAL_FOOTAGE`), approval, and headless MP4 rendering (`POST /remotion/render`) preserving M7 FFmpeg & M6 AI video providers.
- [x] M10.5 Build Obsidian Suite `RemotionStudioPanel` with live interactive `@remotion/player` preview, 3 Production Modes (`MOTION_GRAPHICS`, `CINEMATIC_AI`, `REAL_FOOTAGE`), 1080×1920 / 1920×1080 & 30/60 FPS controls, scene-level editor, and Remotion engine badge in `VideoLibraryPage`.
- [x] M10.6 Write automated M10 tests (`test_remotion_m10.py` including real Windows Remotion MP4 render), verify full M0–M10 regression suite + TypeScript/Vite build, and render real 1080×1920 test video ("Một ngày của lập trình viên") with Vietnamese voiceover, BGM, and visual frame verification.

## Audio System Update — Singing & Narration (MUSIC_VIDEO / NARRATION / HYBRID)
- [x] AU.1 Research official AI Music Generation APIs (Google Lyria v1beta, ElevenLabs Music API, Mureka API, MiniMax Music, Suno/Udio non-API status) and publish 10-criteria comparison matrix (`docs/AUDIO_SYSTEM_MUSIC_PROVIDERS.md`).
- [x] AU.2 Add safe Alembic migration `0009_audio_singing_narration` (`projects.audio_mode`, `song_projects`, `audio_tracks` DSP waveform/beat/BPM/role/approval columns).
- [x] AU.3 Implement independent `IMusicGenerationProvider` (`GoogleLyriaMusicProvider`, `ElevenLabsMusicProvider`, `MurekaMusicProvider`, `ManualMusicImportProvider`) strictly separated from TTS narration (never faking singing with TTS).
- [x] AU.4 Implement real DSP audio analyzer (`audio_analysis_service.py`: FFmpeg PCM decode, RMS waveform envelope, onset beat detection, BPM estimation, honest `AUDIO_ANALYSIS_DRAFT` lyrics timing scaffold) and `music_studio_service.py` (AI lyrics composer + copyright/artist-imitation guard, versioning, approval, timeline editing, Remotion sync).
- [x] AU.5 Build 7 reusable Remotion music components (`LyricsAnimation`, `WordHighlight`, `KaraokeText`, `BeatSyncAnimation`, `MusicVisualizer`, `AnimatedBackground`, `SceneTransition`).
- [x] AU.6 Update Vietnamese UI: 3 Audio Mode selector in project creation (`Video ca nhạc`, `Video thuyết minh`, `Video kết hợp`) + `MusicLyricsStudioPanel` (Lyrics Editor, Music Providers, Real DSP Waveform & Beat Timeline, Hybrid Segments) inside `GenerationCenterPage`, and verify full automated tests including real Remotion Music Video beat-sync & karaoke MP4 render.

## Audio System Update — Free-Only Audio Generation Architecture
- [x] FA.1 Add strict `FREE_ONLY` configuration flags (`AUDIO_MODE=FREE_ONLY`, `ALLOW_PAID_PROVIDERS=false`, `ALLOW_PAID_API_CALLS=false`, `ENABLE_AUTO_BILLING=false`, `LOCAL_PIPER_MODEL_PATH`) in `config.py`, `.env.example`, and `docs/AUDIO_SYSTEM_MUSIC_PROVIDERS.md`.
- [x] FA.2 Enforce 7 explicit provider transparency booleans + `FREE_LOCAL` / `FREE_WEB_MANUAL` / `PAID_DISABLED` classification across Music & Narration registries: activate ONLY `ManualMusicProvider`, `LocalAudioProvider`, `ManualVoiceRecordingProvider`, `ExternalTTSManualImportProvider` (and `LocalTTSProvider` only when Vietnamese local voice is verified); hard-block `GoogleLyriaMusicProvider`, `ElevenLabsMusicProvider`, and `MurekaMusicProvider` with HTTP 403 in `FREE_ONLY` mode.
- [x] FA.3 Upgrade local Audio DSP Analyzer with FFprobe + FFmpeg + Python + Librosa (`sample_rate`, `channels`, RMS waveform, onset detection, beat detection, BPM estimation, audio segmentation) with strict timing provenance (`PROVIDER_SYNCED`, `AUDIO_ANALYSIS_DRAFT`, `USER_EDITED`).
- [x] FA.4 Add Google AI Studio Lyrics Prompt export, Manual Structured Lyrics Paste (`Title`, `Intro`, `Verse`, `Pre-Chorus`, `Chorus`, `Bridge`, `Outro`), `ManualMusicProvider` arrangement handoff (`POST /music-studio/build-handoff`), and Remotion `VoiceoverSubtitle` component.
- [x] FA.5 Upgrade `MusicLyricsStudioPanel` with `FREE_ONLY` policy bar, 7-flag provider cards, locked `PAID_DISABLED` panel, browser mic voice recorder (`MediaRecorder`), and interactive draggable Music Timeline Editor (drag start/end/move lyric bars on Librosa waveform + beat markers with audio sync).
- [x] FA.6 Expand automated tests verifying `FREE_ONLY` 403 paid-provider block, `build-handoff`, `paste-lyrics`, Librosa DSP outputs, narration registry, Remotion/Frontend builds, and secret scan.

## M10 Extension — Antigravity AI Filmmaking Pipeline (Open-Source Skills + Three.js + Remotion)
- [x] AF.1 Audit M0–M10 architecture, local Intel UHD Graphics 730 / 16 GB RAM hardware, and all 6 open-source repositories (`claude-animated-shorts`, `threejs-skills`, `claude-video`, `rea-video`, `cinematic-skills`, `anthropics/skills`); publish `docs/M10_ANTIGRAVITY_FILMMAKING_SPEC.md` and `docs/THIRD_PARTY_LICENSES_MANIFEST.md`.
- [x] AF.2 Add additive Alembic migration `0010_filmmaking_pipeline` (`video_analyses.video_md_content/shot_breakdown_json`, `scenes.shot_plan_json`, `project_bibles.is_reusable_library/spec_json`, `render_outputs.caption_variant/qa_report_json`, `style_blueprints`, `caption_tracks`).
- [x] AF.3 Implement Reference Intelligence `VIDEO.md` generator, Creative Memory `STYLE_BLUEPRINT.md` versioned/approved editor & RAG retrieval, Shot Director scene plans, and reusable Character Bible + Environment Library APIs.
- [x] AF.4 Implement Caption Engine (`words.json` with honest timing provenance, `captions.ass` Vietnamese Unicode 1–3 word & sentence modes with keyword highlights, proofread gating), Intel UHD 730 hardware profile & 1440p iGPU guard, sequential Dual Render (Clean Master + Captioned Final), and 8-point `RENDER_REPORT.md` QA.
- [x] AF.5 Install React 18-compatible `three@0.172.0`, `@react-three/fiber@8.17.10`, `@remotion/three@4.0.551`; build all 12 reusable 2D-in-3D Three.js + Remotion components (`remotion/src/composition/three/`) and hardware-safe `render-video.mjs` (`concurrency=1`, ANGLE + SwiftShader fallback).
- [x] AF.6 Integrate Vietnamese Obsidian Suite UI (`FilmmakingPipelinePanel` tab in `GenerationCenterPage` + `VIDEO.md` export/viewer in `VideoAnalysisReportPage`), write `test_filmmaking_pipeline_m10.py`, and render verified E2E futuristic city 2D-in-3D video (Preview + Clean Master + Captioned Final + Blueprint + QA Report).

## M10.1 & M10.2 — Professional Animation, Semantic Captions & Per-Scene Review
- [x] M10.1 Visual Quality Upgrade: dynamic Vietnamese typography & TikTok safe areas, hide debug HUD by default, full-bleed zero-black-border transitions, 11-shot Camera Direction Engine, 6 distinct 3D environments, 7 character actions + lip-sync, 10-point FFmpeg/Pillow Pixel QA, verified 48s 6-scene film.
- [x] M10.2.1 Upgrade Vietnamese Semantic Caption Engine (`SEMANTIC_PHRASE` compound/boundary-aware grouping, verbatim `original_transcript` preservation, NFC diacritic & spelling audit, `transcript_approved` gate).
- [x] M10.2.2 Implement AI Director 6-point Storyboard Quality Audit, Per-Scene isolated preview rendering (`POST /scenes/{id}/preview`), Contact Sheet generator (`POST /contact-sheet`), and Scene Review API (`PATCH /scenes/{id}/review`).
- [x] M10.2.3 Upgrade continuous keyframe-interpolated Character Animation Rig (`CharacterRigMath.ts`: articulated 2-segment arms/hands/fingers, sitting & standing transitions, smooth within-scene keyframes) + add `MORNING_APARTMENT_WINDOW` & `OFFICE_DESK_SITTING` 3D worlds (8 total environments).
- [x] M10.2.4 Add Scene Review, Contact Sheet viewer & Semantic Transcript Approval UI inside `FilmmakingPipelinePanel.tsx`.
- [x] M10.2.5 Render verified 60-second `1080×1920 @ 30 FPS` test film ("Một ngày làm việc của lập trình viên") with Contact Sheet, multi-timestamp automated Screenshot QA, and pass full regression suite.
- [x] M10.2 Closure (`ACCEPTED`): Captions v2 (`line_break_after`, `CaptionStyleSpec`), Remotion Caption Preview (`captionLayout.ts`, `CaptionOverlayLayer`, workspace sync), Scene Review & SHA-256 `approvedFingerprint` invalidation, non-bypassable Final Render Gate (removed `allow_unapproved_scenes`; mandatory Scene Gate + Caption Gate for all final presets; `PREVIEW_540P` preserved). Verified: Backend 41 passed, Remotion `tsc --noEmit` 0 errors + 3/3 caption preview tests passed, Frontend `npx tsc --noEmit` 0 errors, `FREE_ONLY` ($0), no migration, no real DB / `data/` / `storage/` changes, no commit/push. Noted 11 pre-existing TypeScript build errors outside M10.2 scope (`docs/M10_2_ACCEPTANCE_REPORT.md`).

## M10.3 — Flat Vector Music Video Engine (`FLAT_VECTOR_MUSIC_VIDEO`)
- [x] M10.3.1 Publish M10.3 spec (`docs/M10_3_FLAT_VECTOR_MV_SPEC.md`) and 4 original high-level reference rule artifacts (`REFERENCE_STYLE_BLUEPRINT.md`, `REFERENCE_VISUAL_RULES.json`, `REFERENCE_MOTION_RULES.json`, `REFERENCE_TYPOGRAPHY_RULES.json`) with zero copyrighted asset copying.
- [x] M10.3.2 Build 14 reusable configurable Flat Vector SVG components (`AnimatedTrain`, `TrainStation`, `RailwayTrack`, `CityBuildings`, `Moon`, `Stars`, `Clouds`, `Flowers`, `Smartphone`, `Computer`, `Vehicles`, `Characters`, `DecorativeShapes`, `AnimatedObjects`), 8 bold flat palettes, 11 Vietnamese Kinetic Typography components (`30–65%` canvas occupancy, zero clipping), 8 zero-black-border graphic transitions, and 9 dual-aspect adaptive scene layouts (`remotion/src/composition/flat_vector/`).
- [x] M10.3.3 Add independent `FLAT_VECTOR_MUSIC_VIDEO` production mode & `FLAT_VECTOR_MV` renderer in backend (`flat_vector_mv_service.py` + 4 endpoints in `filmmaking.py`), Creative Memory Style Preset save/retrieval, Music Studio timeline/provenance integration, and sequential dual-aspect rendering (`1920×1080` + `1080×1920` adaptive layouts, NOT cropping).
- [x] M10.3.4 Build dedicated Vietnamese Obsidian Suite UI (`FlatVectorMusicVideoPanel.tsx`) mounted inside `GenerationCenterPage` with all 8 modules and live `16:9` / `9:16` `@remotion/player` preview.
- [x] M10.3.5 Write `test_flat_vector_mv_m10_3.py`, render real 72-second dual-aspect original test MV ("Hành trình sáng tạo trong thành phố tương lai") in BOTH `1920×1080 @ 30 FPS` and `1080×1920 @ 30 FPS`, visually verify extracted PNG frames for both ratios, and pass full regression suite.

## M10.4 — Advanced Visual Quality & Diversity Engine
- [x] M10.4.1 Publish `docs/M10_4_VISUAL_QUALITY_DIVERSITY_SPEC.md`, apply additive Alembic migration `0012_m10_4_visual_diversity_engine` (`visual_creative_briefs` + provenance columns on `visual_candidates`), and define Pydantic v2 schemas.
- [x] M10.4.2 Implement `visual_diversity_service.py` & `/api/v1/visual-engine/*`: 8 distinct 13-field Visual Style Blueprints, Creative Director Brief + approval gate, reusable 11-field Character Bible & 10-field Environment Bible, 15-shot Shot Diversity Report, provider-abstracted Keyframe Review Gate (`LocalAssetProvider` / `ManualImageImportProvider` / `FREE_ONLY`-blocked `GoogleImageProvider`), 3-candidate diff comparison, 13-control style-aware Look-Dev, and 11-point Visual QA + Contact Sheet generator.
- [x] M10.4.3 Build dedicated multi-engine Remotion stages (`LookDevLayer.tsx`, 6-layer parallax `Layered25DSceneStage.tsx`, studio-lit Three.js `Premium3DCartoonStage.tsx`) and wire into `AIContentStudioVideo.tsx` + `render-video.mjs`.
- [x] M10.4.4 Build Vietnamese Obsidian Suite UI (`VisualDiversityStudioPanel.tsx`) mounted as tab `Chất Lượng & Đa Dạng Thị Giác (M10.4)` inside `GenerationCenterPage.tsx`.
- [x] M10.4.5 Write `test_visual_diversity_m10_4.py`, run real 3-style E2E test (Scene A: Flat Vector MV, Scene B: 2.5D Cinematic Illustration, Scene C: Premium 3D Cartoon) with 3 candidates per scene, approval gate, Contact Sheet, `720p` preview + `1080×1920 @ 30 FPS` real MP4 render, visual frame verification, and full regression suite.

## M11 — Target Video Production Engines (`EXPLAINER_2D` & `STYLIZED_3D_STORY`)
- [x] M11.0 Source code safety backup (patch + 118-file ZIP + verified SQLite backup API round-trip), branch `feature/m11-target-video`, read-only audit of `target-video/` references, `docs/M11_TARGET_VIDEO_ARCHITECTURE_AUDIT.md`, `REFERENCE_A_STYLE_BLUEPRINT.md`, `REFERENCE_B_STYLE_BLUEPRINT.md`.
- [x] M11.1 `EXPLAINER_2D` Production Engine: 12 reusable data-driven SVG/React + Remotion components (layered panning world, underground/underwater cutaway, animated character & 14 dynamic-state objects, process arrows, cause-effect connectors, callouts, word-highlight Vietnamese captions), Pydantic contracts, API, Vietnamese UI tab, unit/integration tests, Contact Sheet, Visual QA, and real 60–90s `1080×1920 @ 30 FPS` H.264/AAC original Demo A render.
- [x] M11.1.1 `EXPLAINER_2D` Quality Polish: 5 distinct composition presets (`WIDE_EXPLAINER`, `DETAILED_CUTAWAY`, `TOP_DOWN_PROCESS`, `EQUIPMENT_CLOSEUP`, `FULL_PROCESS_DIAGRAM`) with anti-repetition AI Director selection, 6 expressive character interaction actions (`POINTING`, `INSPECTING`, `WALKING`, `OPERATING_EQUIPMENT`, `EXPLAINING`, `REACTING`), 5 smooth zero-black-border transitions + persistent `StepIndicatorRail`, honest `MINH HỌA (ILLUSTRATIVE)` data accuracy (0 fabricated `%`), 10-check automated Visual QA, pixel-verified 8-scene Contact Sheet, and real 72s `1080×1920 @ 30 FPS` H.264/AAC polished explainer render.
- [x] M11.1.2 Free Creative Asset & Vietnamese Audio Integration (`docs/M11_FREE_CREATIVE_ASSET_AND_AUDIO_SPEC.md`, Alembic `0013_free_creative_asset_and_audio`): Manual External Image Import Pipeline (`Google Gemini / AI Studio`, `Adobe Firefly`, `User Upload`, `Local Assets`) with full Image Provider Metadata (`commercial_usage_status=UNVERIFIED` default), Inkscape SVG layer/color edit & transparent PNG export, Krita raster handoff, lightweight CPU backdrop removal, Character Studio (clear AI-image vs SVG distinction) & Environment Studio (BG/MG/FG + Day/Sunset/Night + approval gate), 6-point Image QA; 10-sentence CPU benchmark of `KorvaTTS` (Apache-2.0, PRIMARY, `0.428x` RTF, `675.7 MB` RSS) vs `ZeroTTS` (MIT, OPTIONAL, `0.977x` RTF, `1920.5 MB` RSS); isolated TTS sidecar worker (`tts_sidecar.py`), FFmpeg+Librosa+Audacity handoff, 7-point Audio QA, Vietnamese Obsidian Suite UI tabs, and real `1080×1920 @ 30 FPS` Remotion MP4 rendered with local KorvaTTS Vietnamese narration (`0 USD API`).
- [ ] M11.2 `STYLIZED_3D_STORY` Production Engine (gated on M11.1 + M11.1.1 completion): 12 Three.js/R3F + GLB systems, toon-outlined characters/worlds, scale metaphors, 2D/3D diagram overlays, 4–6 shot types, and real 60–90s `1080×1920 @ 30 FPS` original Demo B render.
- [ ] M11.3 Visual Development & SVG/PNG/GLB Asset Library Registry extension.
- [ ] M11.4 Audio/Caption Timing & Story Integration refinement.
- [ ] M11.5 Unified Visual QA, Performance & Final Export verification.
