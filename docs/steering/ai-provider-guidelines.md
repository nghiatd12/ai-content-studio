# AI Content Studio — AI Provider Guidelines

## Provider Abstraction Interfaces
All AI integrations sit behind typed abstract interfaces in `backend/app/providers/base.py`:
- `TextGenerationProvider`
- `ResearchProvider`
- `ImageGenerationProvider`
- `VideoGenerationProvider`
- `AudioGenerationProvider`
- `TranscriptionProvider`

Each adapter declares explicit `ProviderCapabilities`, reads configuration from environment / DB `ProviderConfig` (never hardcoded model IDs in business logic), validates inputs, normalizes errors, and returns real `usage_metadata` (tokens/units) when provided by the API.

## Verified SDK & Model Configuration (Checked 2026-12)
- **Gemini Text & Multimodal**:
  - Official SDK: `google-genai` (`from google import genai; from google.genai import types`).
  - Credential: `GEMINI_API_KEY` environment variable (server-side only).
  - Structured output: `types.GenerateContentConfig(response_mime_type="application/json", response_schema=PydanticModel)` returning `response.parsed` and `response.usage_metadata`.
  - Model IDs: Configurable via `GEMINI_TEXT_MODEL` (default `gemini-2.5-flash` or user-selected model discovered from `client.models.list()`). Do not hardcode deprecated model names in business logic.
  - Connection testing: Uses lightweight real SDK call (`client.models.list()` or `models.get(...)`) and measures actual round-trip latency only on explicit user test action.

## Provider Safety & Compliance Rules
- **No Fake AI Results**: When `GEMINI_API_KEY` is missing, return a clear structured error (`PROVIDER_NOT_CONFIGURED`) and show setup guidance in UI. Mock providers exist ONLY in `tests/` and are clearly labeled.
- **No Fabricated Citations**: When search grounding / web research is not active, clearly label generated claims as needing human verification (`fact_check_warnings`) and never invent URLs or fake academic papers.
- **Google Flow**: Implemented strictly as manual handoff/import (export prompts + reference assets; user generates in Flow; import downloaded media/project). No browser scraping, cookie extraction, or undocumented endpoints.
- **Kling**: Disabled by default; only enabled when user supplies valid credentials and official endpoint is verified.
- **TikTok / YouTube URLs**: Use official embed/oEmbed metadata APIs only. Never assume MP4 download or transcript availability; guide user to upload local video files they have rights to analyze.
- **TTS**: Verify Vietnamese voice availability on official API before claiming support.
- **Cost & Secrets Safety**: Never log API keys; redact secrets in logs/diagnostics; show `Chưa xác định` when pricing cannot be verified; require explicit confirmation before expensive multi-take image/video generation.
