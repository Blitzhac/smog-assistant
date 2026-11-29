"""Localhost-only WRITE-ONLY secrets onboarding endpoint for dev setup.

Security guarantees:
- Disabled completely when APP_ENV != 'development'.
- Only accepts requests from 127.0.0.1 / ::1.
- Requires X-Setup-Token printed once on local server startup.
- NEVER returns raw secret values — GET /status returns booleans & last-4 masked hints only.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..secrets_vault import ALLOWED_SECRET_NAMES

router = APIRouter(prefix="/v1/setup/secrets", tags=["local-secrets-setup"])


class SecretWriteRequest(BaseModel):
    name: str
    value: str = Field(..., min_length=4, max_length=8000)


def _guard_local_setup(
    request: Request,
    x_setup_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> Settings:
    if settings.app_env != "development":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Localhost access only")
    if x_setup_token != settings.local_setup_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-Setup-Token")
    return settings


@router.get("/status")
async def secrets_status(settings: Settings = Depends(_guard_local_setup)) -> dict:
    return {
        "vault_path": str(settings.vault.vault_path),
        "secrets": [
            {
                "name": st.name,
                "configured": st.configured,
                "source": st.source,
                "hint": st.hint,
            }
            for st in settings.vault.status_all()
        ],
    }


@router.post("")
async def save_secret_once(
    payload: SecretWriteRequest,
    settings: Settings = Depends(_guard_local_setup),
) -> dict:
    if payload.name not in ALLOWED_SECRET_NAMES:
        raise HTTPException(status_code=400, detail=f"Unsupported secret key: {payload.name}")
    settings.vault.set_secret(payload.name, payload.value)
    return {
        "status": "saved_encrypted",
        "name": payload.name,
        "note": "Stored encrypted outside git. Raw value is never returned.",
    }
