"""Firebase Auth ID token verification, App Check hook, and Fernet health-flag encryption."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet
from fastapi import Depends, Header, HTTPException, status

from .config import Settings, get_settings

logger = logging.getLogger(__name__)
_firebase_initialized = False


@dataclass(frozen=True)
class AuthenticatedUser:
    uid: str
    email: str | None = None
    is_dev_bypass: bool = False


def _ensure_firebase_app(settings: Settings) -> bool:
    global _firebase_initialized
    if _firebase_initialized:
        return True
    raw_sa = settings.get_secret("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not raw_sa:
        return False
    try:
        import firebase_admin  # type: ignore
        from firebase_admin import credentials  # type: ignore

        if raw_sa.strip().startswith("{"):
            cred = credentials.Certificate(json.loads(raw_sa))
        elif Path(raw_sa).is_file():
            cred = credentials.Certificate(raw_sa)
        else:
            return False

        firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        return True
    except Exception as exc:
        logger.warning("Firebase Admin init skipped: %s", exc)
        return False


async def get_current_user(
    authorization: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
    x_firebase_appcheck: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Verify Firebase ID token server-side on every protected request."""
    # Local dev bypass ONLY when explicitly enabled in development environment
    if settings.app_env == "development" and settings.dev_auth_bypass and not authorization:
        return AuthenticatedUser(uid=x_dev_user or "dev-local-user", is_dev_bypass=True)

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer Firebase ID token.",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not _ensure_firebase_app(settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Auth not configured. Run scripts/setup_secrets.py to configure.",
        )

    try:
        from firebase_admin import app_check, auth  # type: ignore

        decoded = auth.verify_id_token(token, check_revoked=True)
        # Verify Firebase App Check (Play Integrity) in non-dev environments
        if settings.app_env != "development":
            if not x_firebase_appcheck:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Missing X-Firebase-AppCheck header.",
                )
            app_check.verify_token(x_firebase_appcheck)

        return AuthenticatedUser(uid=str(decoded["uid"]), email=decoded.get("email"))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase token.",
        )


class HealthFieldEncryptor:
    """Field-level AES-128 Fernet encryption for opt-in household health flags (Part 4)."""

    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or get_settings()
        key = cfg.vault.ensure_health_encryption_key()
        self._fernet = Fernet(key.encode("utf-8"))

    def encrypt_flags(self, health_flags: dict[str, Any]) -> bytes:
        raw = json.dumps(health_flags, sort_keys=True).encode("utf-8")
        return self._fernet.encrypt(raw)

    def decrypt_flags(self, ciphertext: bytes) -> dict[str, Any]:
        raw = self._fernet.decrypt(ciphertext)
        return dict(json.loads(raw.decode("utf-8")))
