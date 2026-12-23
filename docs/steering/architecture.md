# AI Content Studio — Architecture Steering

## Target Stack
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic.
- **Database**: Local SQLite (`WAL` mode, `PRAGMA foreign_keys=ON`) + SQLite FTS5 for creative knowledge retrieval.
- **Background Execution**: Separate Python worker process polling a persistent DB-backed `generation_jobs` table with atomic SQLite claim transactions. No Redis, Kafka, Docker, Kubernetes, or microservices at MVP.
- **Frontend**: React 18+, TypeScript (strict), Vite, Tailwind CSS with Obsidian Suite design tokens, React Router v6.
- **Media Tooling**: FFmpeg + FFprobe (local binaries), Pillow for image handling.
- **AI SDKs**: Official `google-genai` Python SDK for Gemini text/multimodal; pluggable provider adapters for image, video, audio, and transcription.

## Directory Layout
```text
ai-content-studio/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routers (/api/v1/...)
│   │   ├── core/            # config, logging, security/redaction, storage
│   │   ├── db/              # SQLAlchemy base, engine, session
│   │   ├── models/          # ORM models (Project, Script, Job, Usage, Provider...)
│   │   ├── providers/       # Abstract interfaces + concrete adapters (Gemini, etc.)
│   │   ├── schemas/         # Pydantic v2 request/response & AI structured output schemas
│   │   ├── services/        # Application services & workflow state machine
│   │   ├── worker/          # Standalone persistent DB job queue worker
│   │   └── main.py          # FastAPI entrypoint
│   ├── alembic/             # Database migrations
│   ├── tests/               # pytest unit, integration, contract tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/             # Typed HTTP client for /api/v1
│   │   ├── components/      # Shell, UI primitives, Obsidian Suite components
│   │   ├── pages/           # All 16 Stitch routes
│   │   ├── types/           # TypeScript domain contracts
│   │   └── styles/          # Tailwind & Obsidian Suite tokens
│   └── package.json
├── scripts/                 # Windows PowerShell setup/start/stop/test scripts
├── storage/                 # Relocatable local media storage root (gitignored)
├── docs/                    # Implementation plan & IDE-independent specs
└── .kiro/                   # Steering & spec files
```

## Local Storage Convention
```text
storage/
  projects/{project_id}/{source,scripts,research,references,keyframes,images,videos,audio,subtitles,renders,thumbnails}/
  reference-library/{reference_video_id}/{original,audio,transcript,keyframes,analysis}/
  backups/
```
Database stores **relative paths** from `STORAGE_ROOT` plus MIME type, byte size, SHA-256, dimensions, duration, and provenance.

## State Machines & Persistence
- All timestamps are persisted in **UTC** (ISO-8601) and displayed in `Asia/Ho_Chi_Minh` (`UTC+07:00`) in the UI.
- Workflow transitions (`DRAFT -> RESEARCHING -> SCRIPT_REVIEW -> SCRIPT_APPROVED -> ...`) are strictly enforced in application services, never arbitrarily overwritten by the frontend.
- API keys live exclusively on the backend (`.env` or environment variables), never returned raw to the frontend, never logged, and never committed to Git.
