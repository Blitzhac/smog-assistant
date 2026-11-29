"""FastAPI application entrypoint with security headers, CORS allowlist, Sentry, and routers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .logging_config import configure_logging
from .routers import admin_secrets, air, chat, health, household, plan

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger("vayu.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    sentry_dsn = settings.get_secret("SENTRY_DSN")
    if sentry_dsn:
        try:
            import sentry_sdk  # type: ignore

            sentry_sdk.init(dsn=sentry_dsn,traces_sample_rate=0.1)
            logger.info("Sentry initialized (send_default_pii=False)")
        except Exception as exc:
            logger.warning("Sentry init skipped: %s", exc)

    if settings.app_env == "development":
        logger.info(
            "Local dev mode active. Write-only setup endpoint /v1/setup/secrets ready "
            "(use scripts/setup_secrets.py for masked terminal entry)."
        )
    yield


app = FastAPI(
    title="VayuPlan — Smog & Air Pollution Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Firebase-AppCheck", "X-Dev-User", "X-Setup-Token"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(health.router)
app.include_router(air.router)
app.include_router(plan.router)
app.include_router(chat.router)
app.include_router(household.router)
app.include_router(admin_secrets.router)
