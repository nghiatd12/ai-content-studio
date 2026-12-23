# AI Content Studio — Engineering Standards

## General Rules
1. **Incremental Milestone Delivery**: Implement one milestone at a time (M0 -> M1 -> M2 ... -> M9). Complete tests, builds, and acceptance checks before moving on.
2. **Preserve Existing Work**: Never delete or overwrite existing user files or reference assets in `design/` or `docs/`.
3. **Truthful Reporting**: Classify integrations accurately as `Implemented`, `Configured`, `Pending credentials`, or `Not implemented`. Never claim an integration is live if only an interface exists.

## Backend Standards (Python / FastAPI)
- Python 3.12+ type hints everywhere; Pydantic v2 `BaseModel` for all request/response payloads and AI structured outputs.
- SQLAlchemy 2.x mapped columns (`Mapped[...]`, `mapped_column(...)`); Alembic migrations for every schema change.
- SQLite configured with `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON`.
- Structured logging with automatic secret redaction (masking `GEMINI_API_KEY`, bearer tokens, `AIza...` patterns).
- Validation on all server inputs (enum checks, length bounds, state transition validation, filename sanitization).
- Never expose raw stack traces or secret values in HTTP responses; normalize errors into consistent Vietnamese-friendly API error payloads (`code`, `message`, `detail`, `retryable`).

## Frontend Standards (React / TypeScript / Tailwind)
- TypeScript `strict: true`; zero `any` unless justified.
- Convert Stitch prototypes into typed, stateful React components; never embed static `code.html` files or Tailwind CDN scripts.
- Every view must handle `loading`, `empty`, `error`, and `success` states explicitly.
- No hardcoded demo metrics, fake credit balances, fake latencies, or fake connected statuses.
- Keep UI labels 100% Vietnamese and consistent with Obsidian Suite tokens.

## Testing & Verification
- **Backend**: `pytest` covering domain models, state transitions, API endpoints, script versioning/approval, error normalization, and mocked provider contract tests (zero API credits spent in automated tests).
- **Database**: Verify `alembic upgrade head` cleanly creates/updates SQLite schema and persists data across restarts.
- **Frontend**: `tsc --noEmit`, `npm run build`, and component/unit tests where applicable.
- **Smoke Tests**: Live provider smoke tests run ONLY when explicitly invoked with a configured real API key.
- **Visual QA**: Verify rendered pages at 1440x900 / 1280x900 against `design/references/screens/*.png`.
