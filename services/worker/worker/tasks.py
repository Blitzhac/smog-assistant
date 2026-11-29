"""ARQ async jobs: H3 seed-grid ingestion + anti-spam per-cell alert fanout (Parts 2 & 8)."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from vayu_engine.regions.delhi import DELHI_NCR_SEED_LOCATIONS

from .push import send_aqi_push_alert

IST = timezone(timedelta(hours=5, minutes=30))
logger = logging.getLogger("vayu.worker")

HYSTERESIS_MARGIN_AQI = 15
DAILY_ALERT_CAP = 3


@dataclass
class AlertDecision:
    should_send: bool
    reason: str
    template_message: str | None = None


def evaluate_alert_rule(
    current_aqi: int,
    user_threshold: int,
    local_hour: int,
    quiet_start: int,
    quiet_end: int,
    alerts_sent_today: int,
    last_alerted_aqi: int | None,
) -> AlertDecision:
    """Template-only anti-spam alert evaluator (quiet hours, cap, hysteresis)."""
    in_quiet = (
        (local_hour >= quiet_start or local_hour < quiet_end)
        if quiet_start > quiet_end
        else (quiet_start <= local_hour < quiet_end)
    )
    if in_quiet:
        return AlertDecision(False, "quiet_hours")

    if alerts_sent_today >= DAILY_ALERT_CAP:
        return AlertDecision(False, "daily_cap_reached")

    if current_aqi < user_threshold:
        return AlertDecision(False, "below_threshold")

    if last_alerted_aqi is not None and current_aqi < (last_alerted_aqi + HYSTERESIS_MARGIN_AQI):
        return AlertDecision(False, "hysteresis_cooldown")

    msg = (
        f"Air Quality Alert: Local AQI reached {current_aqi} (above your {user_threshold} limit). "
        "Keep windows shut, shift outdoor plans to midday, and use a snug N95 mask outdoors."
    )
    return AlertDecision(True, "triggered", template_message=msg)


async def refresh_delhi_seed_grid(ctx: dict) -> dict:
    """Refresh all Delhi NCR seed H3 cells on a 30-minute schedule."""
    from app.air.providers.open_meteo import OpenMeteoProvider
    from app.air.resolver import AirDataResolver

    resolver = AirDataResolver(providers=[OpenMeteoProvider()], redis_client=ctx.get("redis"))
    refreshed = 0
    for loc in DELHI_NCR_SEED_LOCATIONS:
        try:
            await resolver.get_air(float(loc["lat"]), float(loc["lng"]), region_code="delhi_ncr")
            refreshed += 1
        except Exception as exc:
            logger.warning("Seed refresh failed for %s: %s", loc["name"], exc)
    return {"refreshed_cells": refreshed, "timestamp": datetime.now(timezone.utc).isoformat()}


def _h3_to_latlng(cell: str) -> tuple[float, float]:
    """Convert an H3 cell index to (lat, lng) across h3 v3 and v4."""
    import h3

    if hasattr(h3, "cell_to_latlng"):
        return h3.cell_to_latlng(cell)
    return h3.h3_to_geo(cell)


async def check_household_alerts(ctx: dict) -> dict:
    """Poll AQI for households with push tokens and send threshold alerts."""
    from app.air.providers.open_meteo import OpenMeteoProvider
    from app.air.resolver import AirDataResolver

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        logger.error("DATABASE_URL is not set in worker environment.")
        return {"error": "missing_database_url"}

    redis = ctx["redis"]
    resolver = AirDataResolver(providers=[OpenMeteoProvider()], redis_client=redis)
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")

    sent = 0
    skipped = 0
    cleared = 0

    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as conn:
            result = await conn.execute(
                text(
                    """
                SELECT h.id,
                    h.region_code,
                    h.h3_cell,
                   h.expo_push_token,
                   COALESCE(ap.aqi_threshold, 250) AS alert_aqi_threshold,
                   COALESCE(ap.quiet_start_hour, 22) AS quiet_hours_start,
                   COALESCE(ap.quiet_end_hour, 7) AS quiet_hours_end
                FROM households h
                LEFT JOIN alert_preferences ap ON ap.household_id = h.id
                WHERE h.expo_push_token IS NOT NULL
                AND COALESCE(ap.alerts_enabled, true) = true
                    """
                )
            )
            households = result.mappings().all()

        for hh in households:
            hh_id = str(hh["id"])
            region_code = hh["region_code"] or "delhi_ncr"

            try:
                lat, lng = _h3_to_latlng(hh["h3_cell"])
                air = await resolver.get_air(
                    float(lat),
                    float(lng),
                    region_code=region_code,
                )
            except Exception as exc:
                logger.warning("AQI lookup failed for household %s: %s", hh_id, exc)
                skipped += 1
                continue

            current_aqi = (
                air.get("aqi")
                if isinstance(air, dict)
                else getattr(air, "aqi", None)
            )
            if current_aqi is None:
                skipped += 1
                continue
            current_aqi = int(round(current_aqi))

            count_key = f"alert:count:{hh_id}:{today_str}"
            last_aqi_key = f"alert:last_aqi:{hh_id}:{today_str}"

            raw_count = await redis.get(count_key)
            raw_last_aqi = await redis.get(last_aqi_key)
            alerts_sent_today = int(raw_count) if raw_count else 0
            last_alerted_aqi = int(raw_last_aqi) if raw_last_aqi else None

            decision = evaluate_alert_rule(
                current_aqi=current_aqi,
                user_threshold=int(hh["alert_aqi_threshold"]),
                local_hour=now_ist.hour,
                quiet_start=int(hh["quiet_hours_start"]),
                quiet_end=int(hh["quiet_hours_end"]),
                alerts_sent_today=alerts_sent_today,
                last_alerted_aqi=last_alerted_aqi,
            )

            if not decision.should_send:
                skipped += 1
                continue

            city_label = region_code.replace("_", " ").title()
            push_result = await send_aqi_push_alert(
                token=hh["expo_push_token"],
                city=city_label,
                current_aqi=current_aqi,
                threshold=int(hh["alert_aqi_threshold"]),
            )

            if push_result.get("status") == "ok":
                await redis.set(count_key, str(alerts_sent_today + 1), ex=86400)
                await redis.set(last_aqi_key, str(current_aqi), ex=86400)
                sent += 1
            elif push_result.get("status") == "unregistered":
                async with engine.begin() as conn:
                    await conn.execute(
                        text("UPDATE households SET expo_push_token = NULL WHERE id = :id"),
                        {"id": hh["id"]},
                    )
                cleared += 1
    finally:
        await engine.dispose()

    return {
        "checked": len(households),
        "sent": sent,
        "skipped": skipped,
        "cleared": cleared,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }