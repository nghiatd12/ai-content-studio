# AI Content Studio — Technical Design Specification (M0 & M1)

## 1. Domain Model & Database Schema (SQLite + SQLAlchemy 2.x + Alembic)

### Core Tables (Implemented in M0/M1)
- `projects`: `id (UUID str)`, `title`, `project_type (KNOWLEDGE | AI_FILM)`, `status`, `description`, `platform`, `aspect_ratio`, `target_duration_sec`, `language`, `is_deleted`, `created_at`, `updated_at`.
- `creative_briefs`: `id`, `project_id (FK unique)`, `topic`, `category`, `target_audience`, `tone`, `content_mode (KNOWLEDGE_BASED | PERSONAL_EXPERIENCE | CREATIVE_STORYTELLING)`, `narration_style`, `visual_style`, `additional_instructions`, `updated_at`.
- `research_sources`: `id`, `project_id (FK)`, `title`, `url`, `publisher`, `excerpt`, `source_type (USER_NOTE | USER_LINK | USER_DOCUMENT | MODEL_REFERENCE)`, `verification_status (VERIFIED | NEEDS_VERIFICATION | UNVERIFIED)`, `created_at`.
- `scripts`: `id`, `project_id (FK unique)`, `current_version_id`, `approval_status (DRAFT | IN_REVIEW | APPROVED | REVISION_REQUESTED)`, `updated_at`.
- `script_versions`: `id`, `script_id (FK)`, `version_no`, `title`, `content_brief_json`, `structured_sections_json`, `full_text`, `fact_check_warnings_json`, `generation_metadata_json`, `change_summary`, `created_at`.
- `approvals`: `id`, `target_type (SCRIPT | STORYBOARD | VISUAL | TAKE | FINAL)`, `target_id`, `project_id (FK)`, `state (APPROVED | REJECTED | CHANGES_REQUESTED)`, `user_note`, `created_at`.
- `generation_jobs`: `id`, `project_id (FK nullable)`, `job_type`, `provider`, `model`, `input_json`, `output_json`, `status (PENDING | QUEUED | RUNNING | WAITING_PROVIDER | SUCCEEDED | FAILED | CANCELLED)`, `progress (0-100)`, `provider_task_id`, `retry_count`, `error_code`, `error_message`, `cost_estimate_usd`, `actual_usage_json`, `started_at`, `completed_at`, `created_at`, `updated_at`.
- `job_events`: `id`, `job_id (FK)`, `event_type`, `message`, `payload_json`, `created_at`.
- `provider_configs`: `id`, `provider_key (unique)`, `display_name`, `capability`, `enabled`, `default_model`, `region`, `endpoint`, `credential_env_var`, `extra_config_json`, `last_test_status`, `last_test_latency_ms`, `last_test_message`, `last_tested_at`, `updated_at`.
- `usage_ledger`: `id`, `job_id (FK nullable)`, `project_id (FK nullable)`, `provider`, `model`, `capability`, `input_tokens`, `output_tokens`, `total_tokens`, `usage_units_json`, `estimated_cost_usd`, `actual_cost_usd`, `currency`, `price_source`, `recorded_at`.
- `app_settings`: `key (PK)`, `value_json`, `updated_at` (stores local creator profile name, default language, timezone `Asia/Ho_Chi_Minh`, render defaults, monthly budget threshold, storage info).

## 2. Workflow State Machine (Project)
Allowed transitions enforced by `ProjectWorkflowService`:
- `DRAFT` -> `RESEARCHING`, `SCRIPT_REVIEW`, `PAUSED`, `CANCELLED`
- `RESEARCHING` -> `SCRIPT_REVIEW`, `FAILED`, `PAUSED`, `CANCELLED`
- `SCRIPT_REVIEW` -> `RESEARCHING`, `SCRIPT_APPROVED`, `PAUSED`, `CANCELLED`
- `SCRIPT_APPROVED` -> `SCRIPT_REVIEW` (re-open for edits), `STORYBOARD_REVIEW`, `PAUSED`, `CANCELLED`
- `FAILED` -> `DRAFT`, `RESEARCHING`, `SCRIPT_REVIEW`
- `PAUSED` -> `DRAFT`, `RESEARCHING`, `SCRIPT_REVIEW`, `SCRIPT_APPROVED`

## 3. Provider Architecture (`backend/app/providers/`)
- `base.py`:
  - `ProviderStatus`, `ProviderCapabilities`, `TextGenerationRequest`, `TextGenerationResult`, `UsageMetadata`, `ProviderError` (normalized error codes: `PROVIDER_NOT_CONFIGURED`, `AUTH_ERROR`, `QUOTA_EXCEEDED`, `NETWORK_ERROR`, `INVALID_RESPONSE`, `TIMEOUT`, `UNKNOWN_ERROR`).
  - Abstract bases: `TextGenerationProvider`, `ResearchProvider`, `ImageGenerationProvider`, `VideoGenerationProvider`, `AudioGenerationProvider`, `TranscriptionProvider`.
- `gemini_text.py`:
  - Uses official `google-genai` SDK (`genai.Client(api_key=...)`).
  - Supports structured Pydantic outputs (`response_mime_type="application/json"`, `response_schema=...`) for:
    1. Full Knowledge Script generation (`StructuredKnowledgeScriptOutput`).
    2. Section rewrite / Hook regeneration / CTA regeneration / Shorten / Expand (`SectionRewriteOutput`).
  - Extracts real `prompt_token_count`, `candidates_token_count`, `total_token_count` from `response.usage_metadata`.
  - Live connection test via `client.models.list()` returning actual latency and available generateContent models.
  - Prompt construction explicitly instructs Gemini:
    - Write in the target language (default Vietnamese).
    - Never fabricate URLs, studies, or statistics; flag any factual claim that needs verification inside `fact_check_warnings`.
    - Incorporate user-supplied `research_sources` when present and cite them cleanly.

## 4. API Contract (`/api/v1`)
### System & Health
- `GET /health` (root) and `GET /api/v1/health`: DB status, storage path, FFmpeg availability, worker status, configured providers summary.
- `GET /api/v1/dashboard`: Real DB aggregates (project counts, recent projects, active/recent jobs, real usage summary, recent activity events).

### Projects & Knowledge Studio (M1)
- `GET /api/v1/projects`: List projects with filters (`project_type`, `status`, `q`).
- `POST /api/v1/projects`: Create project + initial `CreativeBrief` + empty `Script`.
- `GET /api/v1/projects/{id}`: Full project detail (brief, sources, current script + version summary, approvals, recent jobs).
- `PATCH /api/v1/projects/{id}`: Update project metadata and/or creative brief.
- `DELETE /api/v1/projects/{id}`: Soft delete project.
- `POST /api/v1/projects/{id}/sources`: Add a user research source (note/link/excerpt).
- `DELETE /api/v1/projects/{id}/sources/{source_id}`: Remove a research source.
- `POST /api/v1/projects/{id}/generate-script`: Invoke Gemini text provider to generate full structured brief + outline + hook + narration sections + CTA + takeaways + fact-check warnings; saves new `ScriptVersion`, `GenerationJob`, and `UsageLedger`.
- `GET /api/v1/projects/{id}/script`: Get script + all versions.
- `PATCH /api/v1/projects/{id}/script`: Save manual edits as a new draft version or update current draft cleanly.
- `POST /api/v1/projects/{id}/script/versions`: Explicitly create a named/checkpoint version snapshot.
- `POST /api/v1/projects/{id}/script/rewrite-section`: Use Gemini to rewrite a specific section or regenerate hook/ending/shorten/expand; returns proposed update or creates new version.
- `POST /api/v1/projects/{id}/approve-script`: Validate non-empty script, create `Approval` record, transition `SCRIPT_REVIEW -> SCRIPT_APPROVED`.

### Providers, Jobs, Usage & Settings
- `GET /api/v1/providers`: List all provider configs with real env-key presence (masked hint only, never raw key).
- `PATCH /api/v1/providers/{provider_key}`: Update non-secret config (`default_model`, `region`, `enabled`).
- `POST /api/v1/providers/{provider_key}/test`: Run real connection test (for Gemini) or return honest status for unimplemented providers.
- `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `POST /api/v1/jobs/{id}/cancel`, `POST /api/v1/jobs/{id}/retry`.
- `GET /api/v1/usage/summary`, `GET /api/v1/usage/ledger`.
- `GET /api/v1/settings`, `PATCH /api/v1/settings`.

## 5. Worker Process (`backend/app/worker/runner.py`)
- Polls `generation_jobs` for `QUEUED` jobs using atomic `UPDATE ... WHERE id = ... AND status = 'QUEUED'` claim logic under SQLite `WAL` mode.
- Updates heartbeat timestamp in `app_settings` (`worker_heartbeat`) so `/health` accurately reports whether the local worker process is online or stopped.
- Supports graceful shutdown on SIGINT/SIGTERM and logs job lifecycle events into `job_events`.
