from __future__ import annotations

import logging
import os
import signal
import time
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.models import AppSetting, GenerationJob, JobEvent, JobStatus
from app.services.system_service import WORKER_HEARTBEAT_KEY

logger = logging.getLogger("ai_content_studio.worker")
_STOP_REQUESTED = False


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _handle_signal(signum: int, _frame: object) -> None:
    global _STOP_REQUESTED
    logger.info("Worker received signal %s; shutting down gracefully...", signum)
    _STOP_REQUESTED = True


def record_heartbeat(db: Session) -> None:
    now_iso = _utcnow().isoformat()
    payload = {"last_seen_utc": now_iso, "pid": os.getpid(), "status": "ONLINE"}
    row = db.query(AppSetting).filter(AppSetting.key == WORKER_HEARTBEAT_KEY).first()
    if row is None:
        db.add(AppSetting(key=WORKER_HEARTBEAT_KEY, value_json=payload))
    else:
        row.value_json = payload
        row.updated_at = _utcnow()
    db.commit()


def claim_next_queued_job(db: Session) -> GenerationJob | None:
    """Atomically claim one QUEUED job under SQLite WAL to avoid duplicate execution."""
    candidate = (
        db.query(GenerationJob)
        .filter(GenerationJob.status == JobStatus.QUEUED.value)
        .order_by(GenerationJob.created_at.asc())
        .first()
    )
    if candidate is None:
        return None

    now = _utcnow()
    stmt = (
        update(GenerationJob)
        .where(
            GenerationJob.id == candidate.id,
            GenerationJob.status == JobStatus.QUEUED.value,
        )
        .values(
            status=JobStatus.RUNNING.value,
            progress=10,
            started_at=now,
            updated_at=now,
        )
    )
    result = db.execute(stmt)
    if result.rowcount != 1:
        db.rollback()
        return None

    db.add(
        JobEvent(
            job_id=candidate.id,
            event_type="CLAIMED",
            message=f"Worker (PID {os.getpid()}) đã nhận xử lý tác vụ.",
        )
    )
    db.commit()
    return db.query(GenerationJob).filter(GenerationJob.id == candidate.id).first()


def execute_job(db: Session, job: GenerationJob) -> None:
    """Dispatch queued background jobs."""
    if job.job_type == "SYSTEM_PING":
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.output_json = {"ok": True, "processed_by_pid": os.getpid()}
        job.completed_at = _utcnow()
        db.add(
            JobEvent(
                job_id=job.id,
                event_type="SUCCEEDED",
                message="Hoàn tất kiểm tra hàng đợi worker nền.",
            )
        )
        db.commit()
        return

    if job.job_type == "REFERENCE_VIDEO_ANALYSIS":
        from app.services.reference_service import process_reference_analysis_job

        process_reference_analysis_job(db, job.id)
        return

    job.status = JobStatus.FAILED.value
    job.progress = 100
    job.error_code = "JOB_HANDLER_NOT_IMPLEMENTED"
    job.error_message = (
        f"Loại tác vụ nền '{job.job_type}' chưa có bộ xử lý ở milestone hiện tại."
    )
    job.completed_at = _utcnow()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="FAILED",
            message=job.error_message,
        )
    )
    db.commit()


def run_once(db: Session) -> bool:
    record_heartbeat(db)
    job = claim_next_queued_job(db)
    if job is None:
        return False
    logger.info("Executing job %s (%s)", job.id, job.job_type)
    execute_job(db, job)
    return True


def run_worker_forever() -> None:
    configure_logging()
    settings = get_settings()
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    logger.info(
        "AI Content Studio worker started (poll=%.1fs, pid=%s)",
        settings.worker_poll_interval_seconds,
        os.getpid(),
    )

    while not _STOP_REQUESTED:
        db = SessionLocal()
        try:
            processed = run_once(db)
        except Exception as exc:  # pragma: no cover - defensive worker loop
            logger.exception("Worker iteration failed: %s", exc)
            processed = False
        finally:
            db.close()

        if not processed:
            time.sleep(settings.worker_poll_interval_seconds)

    logger.info("Worker stopped cleanly.")


if __name__ == "__main__":
    run_worker_forever()
