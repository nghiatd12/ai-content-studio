from __future__ import annotations

import logging
import re
from typing import Any

_SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z\-_]{16,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token|authorization)\s*[:=]\s*['\"]?([A-Za-z0-9\-_\.]{8,})['\"]?"),
    re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Scrub potential API keys and bearer tokens from log strings."""
    if not text:
        return text
    redacted = text
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    return redacted


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        root.addHandler(handler)
    else:
        for h in root.handlers:
            if not any(isinstance(f, SecretRedactingFilter) for f in h.filters):
                h.addFilter(SecretRedactingFilter())
    root.setLevel(level)
    return logging.getLogger("ai_content_studio")


def safe_error_detail(exc: Any) -> str:
    return redact_secrets(str(exc))
