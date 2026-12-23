from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.core.storage import (
    detect_ffmpeg,
    ensure_storage_root,
    get_storage_usage_bytes,
    sanitize_segment,
)
from app.schemas.production import (
    BackupInfoResponse,
    BackupRestoreResponse,
    BackupVerifyResponse,
    DiagnosticsResponse,
    TempCleanupResponse,
)
from app.services.system_service import get_worker_status, list_provider_configs


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _resolve_sqlite_db_path(db: Session) -> Path | None:
    bind = db.get_bind()
    db_file = getattr(bind.url, "database", None)
    if not db_file or db_file == ":memory:":
        return None
    return Path(str(db_file)).resolve()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _backups_dir() -> Path:
    d = ensure_storage_root() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def create_backup(db: Session) -> BackupInfoResponse:
    storage_root = ensure_storage_root().resolve()
    backups_dir = _backups_dir().resolve()
    db_path = _resolve_sqlite_db_path(db)

    stamp = _utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"ai_content_studio_backup_{stamp}.zip"
    zip_path = (backups_dir / filename).resolve()

    checksums: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        db_snapshot = tmp_dir / "ai_content_studio.db"

        if db_path and db_path.exists():
            # Safe online SQLite backup API (WAL-safe, consistent snapshot)
            src_conn = sqlite3.connect(str(db_path))
            dst_conn = sqlite3.connect(str(db_snapshot))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if db_snapshot.exists():
                arc = "database/ai_content_studio.db"
                zf.write(db_snapshot, arcname=arc)
                checksums[arc] = _sha256_file(db_snapshot)

            for folder_name in ("projects", "reference-library"):
                folder = storage_root / folder_name
                if not folder.exists():
                    continue
                for file_path in folder.rglob("*"):
                    if not file_path.is_file():
                        continue
                    if "_tmp_" in file_path.parts:
                        continue
                    rel = file_path.relative_to(storage_root).as_posix()
                    arc = f"storage/{rel}"
                    zf.write(file_path, arcname=arc)
                    checksums[arc] = _sha256_file(file_path)

            manifest = {
                "format_version": 1,
                "created_at_utc": _utcnow().isoformat(),
                "app_version": get_settings().app_version,
                "files_count": len(checksums),
                "checksums": checksums,
            }
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    return BackupInfoResponse(
        filename=filename,
        size_bytes=zip_path.stat().st_size,
        created_at=_utcnow(),
        files_count=len(checksums),
        verified=True,
        manifest_summary={
            "has_database": "database/ai_content_studio.db" in checksums,
            "media_files": sum(1 for k in checksums if k.startswith("storage/")),
        },
    )


def list_backups() -> list[BackupInfoResponse]:
    backups_dir = _backups_dir()
    items: list[BackupInfoResponse] = []
    for zpath in sorted(backups_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
        files_count: int | None = None
        summary: dict[str, Any] = {}
        try:
            with zipfile.ZipFile(zpath, "r") as zf:
                if "manifest.json" in zf.namelist():
                    m = json.loads(zf.read("manifest.json").decode("utf-8"))
                    files_count = int(m.get("files_count", 0))
                    cs = m.get("checksums") or {}
                    summary = {
                        "has_database": "database/ai_content_studio.db" in cs,
                        "media_files": sum(1 for k in cs if str(k).startswith("storage/")),
                    }
        except Exception:
            pass
        st = zpath.stat()
        items.append(
            BackupInfoResponse(
                filename=zpath.name,
                size_bytes=st.st_size,
                created_at=datetime.fromtimestamp(st.st_mtime, tz=timezone.utc),
                files_count=files_count,
                manifest_summary=summary,
            )
        )
    return items


def _resolve_backup_file(filename: str) -> Path:
    safe_name = sanitize_segment(Path(filename).name)
    backups_dir = _backups_dir().resolve()
    candidate = (backups_dir / safe_name).resolve()
    if backups_dir not in candidate.parents or not candidate.exists():
        raise LookupError("Không tìm thấy tệp sao lưu yêu cầu.")
    return candidate


def verify_backup(filename: str) -> BackupVerifyResponse:
    zpath = _resolve_backup_file(filename)
    mismatched: list[str] = []
    checked = 0
    try:
        with zipfile.ZipFile(zpath, "r") as zf:
            if "manifest.json" not in zf.namelist():
                return BackupVerifyResponse(
                    filename=zpath.name,
                    ok=False,
                    checked_files=0,
                    mismatched_files=["manifest.json"],
                    message="Tệp sao lưu thiếu manifest.json để đối chiếu toàn vẹn SHA-256.",
                )
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            checksums: dict[str, str] = manifest.get("checksums") or {}
            for arc_name, expected in checksums.items():
                checked += 1
                if arc_name not in zf.namelist():
                    mismatched.append(f"{arc_name} (thiếu tệp)")
                    continue
                actual = hashlib.sha256(zf.read(arc_name)).hexdigest()
                if actual != expected:
                    mismatched.append(f"{arc_name} (sai SHA-256)")
    except zipfile.BadZipFile:
        return BackupVerifyResponse(
            filename=zpath.name,
            ok=False,
            checked_files=0,
            mismatched_files=[zpath.name],
            message="Tệp sao lưu ZIP bị hỏng cấu trúc.",
        )

    ok = len(mismatched) == 0
    return BackupVerifyResponse(
        filename=zpath.name,
        ok=ok,
        checked_files=checked,
        mismatched_files=mismatched,
        message=(
            f"Xác minh toàn vẹn thành công: {checked}/{checked} tệp khớp SHA-256."
            if ok
            else f"Phát hiện {len(mismatched)} tệp không khớp mã kiểm tra toàn vẹn."
        ),
    )


def restore_backup(db: Session, filename: str, *, confirm_restore: bool) -> BackupRestoreResponse:
    if not confirm_restore:
        raise ValueError("Vui lòng xác nhận khôi phục (confirm_restore=true) vì thao tác này sẽ ghi đè dữ liệu hiện tại.")

    verification = verify_backup(filename)
    if not verification.ok:
        raise ValueError(f"Từ chối khôi phục vì bản sao lưu không vượt qua kiểm tra toàn vẹn: {verification.message}")

    zpath = _resolve_backup_file(filename)
    storage_root = ensure_storage_root().resolve()
    db_path = _resolve_sqlite_db_path(db)

    restored_count = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(zpath, "r") as zf:
            for member in zf.namelist():
                if member == "manifest.json" or member.endswith("/"):
                    continue
                if ".." in Path(member).parts:
                    continue
                if member == "database/ai_content_studio.db" and db_path is not None:
                    extracted_db = tmp_dir / "restore.db"
                    extracted_db.write_bytes(zf.read(member))
                    # Close current session transaction and restore safely using SQLite backup API
                    db.close()
                    src = sqlite3.connect(str(extracted_db))
                    dst = sqlite3.connect(str(db_path))
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                        src.close()
                    restored_count += 1
                elif member.startswith("storage/"):
                    rel = member.removeprefix("storage/")
                    dest = (storage_root / rel).resolve()
                    if storage_root in dest.parents:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(zf.read(member))
                        restored_count += 1

    return BackupRestoreResponse(
        ok=True,
        filename=zpath.name,
        restored_files=restored_count,
        message=f"Đã khôi phục thành công {restored_count} tệp (gồm CSDL & media) từ bản sao lưu '{zpath.name}'.",
    )


def cleanup_temp_files() -> TempCleanupResponse:
    storage_root = ensure_storage_root().resolve()
    removed = 0
    reclaimed = 0
    for path in list(storage_root.rglob("_tmp_*")):
        if path.is_dir():
            for child in path.rglob("*"):
                if child.is_file():
                    try:
                        reclaimed += child.stat().st_size
                        removed += 1
                    except OSError:
                        pass
            shutil.rmtree(path, ignore_errors=True)
    for tmp_file in list(storage_root.rglob("*.tmp")):
        if tmp_file.is_file():
            try:
                reclaimed += tmp_file.stat().st_size
                tmp_file.unlink(missing_ok=True)
                removed += 1
            except OSError:
                pass
    return TempCleanupResponse(
        removed_files=removed,
        reclaimed_bytes=reclaimed,
        message=(
            f"Đã dọn {removed} tệp tạm, giải phóng {reclaimed / (1024 * 1024):.2f} MB."
            if removed > 0
            else "Không có tệp tạm dư thừa cần dọn."
        ),
    )


def get_diagnostics(db: Session) -> DiagnosticsResponse:
    settings = get_settings()
    storage_root = ensure_storage_root().resolve()

    db_ok = True
    wal_mode = "unknown"
    try:
        db.execute(text("SELECT 1"))
        row = db.execute(text("PRAGMA journal_mode")).fetchone()
        if row:
            wal_mode = str(row[0])
    except Exception as exc:
        db_ok = False
        wal_mode = redact_secrets(str(exc))

    providers = list_provider_configs(db)
    recent_logs: list[str] = []
    # Collect safe redacted log lines from repo logs/ if present
    log_dir = Path(settings.resolved_storage_root).parent / "logs"
    if log_dir.exists():
        for log_file in sorted(log_dir.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:2]:
            try:
                lines = log_file.read_text(encoding="utf-8", errors="ignore").splitlines()[-25:]
                for ln in lines:
                    recent_logs.append(f"[{log_file.name}] {redact_secrets(ln)}")
            except OSError:
                pass

    return DiagnosticsResponse(
        generated_at_utc=_utcnow(),
        os_platform=f"{platform.system()} {platform.release()} ({platform.machine()})",
        python_version=sys.version.split()[0],
        app_version=settings.app_version,
        database_status={"ok": db_ok, "journal_mode": wal_mode},
        storage_status={
            "root": str(storage_root),
            "used_bytes": get_storage_usage_bytes(storage_root),
            "backups_count": len(list_backups()),
        },
        ffmpeg_status=detect_ffmpeg(),
        worker_status=get_worker_status(db),
        providers_summary=[
            {
                "provider_key": p.provider_key,
                "display_name": p.display_name,
                "capability": p.capability,
                "implementation_status": p.implementation_status,
                "configured": p.configured,
                "default_model": p.default_model,
            }
            for p in providers
        ],
        recent_logs_redacted=recent_logs[-40:],
    )
