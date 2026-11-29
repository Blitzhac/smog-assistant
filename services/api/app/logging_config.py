"""Structured JSON logging with automatic PII and API key redaction."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from vayu_engine.safety import strip_pii

from .secrets_vault import LocalSecretsVault


class RedactingJsonFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__()
        self._vault = LocalSecretsVault()

    def _scrub(self, text: str) -> str:
        scrubbed = strip_pii(text)
        for secret_val in self._vault.active_secret_values():
            if secret_val in scrubbed:
                scrubbed = scrubbed.replace(secret_val, "[SECRET_REDACTED]")
        return scrubbed

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": self._scrub(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = self._scrub(self.formatException(record.exc_info))
        return json.dumps(payload)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(RedactingJsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
