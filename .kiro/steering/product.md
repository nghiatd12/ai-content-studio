# AI Content Studio — Product Steering

## Product Vision
AI Content Studio is a **local-first, single-user Windows desktop web application** for personal content creation and AI-assisted video production. It combines three core capabilities:

1. **Knowledge & Film Creation**: Go from topic/idea to structured brief, outline, narration script, storyboard, reference visuals, video takes, voiceover/subtitles, and FFmpeg-rendered MP4.
2. **Video Reference Lab**: Analyze uploaded videos (primary full-analysis workflow) or TikTok/YouTube URLs (official embed/metadata only; upload required for deep analysis) to extract hooks, storytelling patterns, visuals, camera movement, editing rhythm, audio, and timestamped evidence.
3. **Creative Knowledge Base & Reuse**: Store approved, structured `CreativeTechnique` and `StyleCollection` entries with source provenance (timestamps, keyframes, analysis IDs) and retrieve them via SQLite FTS5 RAG when generating new original content.

## Non-Goals (MVP)
- Not a multi-tenant SaaS platform: no cloud authentication, subscriptions, credit purchase flows, payment methods, or Enterprise tiers.
- No model fine-tuning: "AI learning" strictly means structured knowledge storage and retrieval (RAG/FTS5).
- No scraping, cookie extraction, DRM bypass, or undocumented private APIs (TikTok, YouTube, Google Flow).
- No fabricated AI outputs, fake credits, fake latency, or unverified quality percentages.

## Core Product Rules
- **Human-in-the-loop quality gates**: Users review and approve scripts, insights, storyboards, visual keyframes, video takes, and final renders.
- **Multi-take selection**: Never auto-pick the first video take; allow limited multi-take generation with explicit cost confirmation.
- **100% Vietnamese UI**: Default interface language is Vietnamese. Widely accepted production/tech terms (`Hook`, `Storyboard`, `Scene`, `Prompt`, `Render`, `Timeline`, `B-roll`, `Color Grading`, `Gemini`, `Veo`, `Kling`, `FFmpeg`, `TikTok`, `YouTube`) remain consistent. Mockup English style/category labels must be localized into Vietnamese in UI while optionally storing slugs internally.
- **Originality & Copyright**: Learn general techniques; never copy source transcripts verbatim or clone protected identities/assets without rights.
- **Honest states**: Unimplemented milestone screens must clearly show "Chưa triển khai" / empty state; unconfigured providers must clearly show "Chưa cấu hình" with setup instructions.
