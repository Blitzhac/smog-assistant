"""Household profile + DPDP Act 2023 consent, export, and one-tap deletion backed by Postgres RLS."""

from __future__ import annotations

from datetime import UTC, datetime,timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..air.h3_utils import snap_to_h3_cell
from ..db import get_db_session, set_rls_user_context
from ..security import AuthenticatedUser, HealthFieldEncryptor, get_current_user

router = APIRouter(prefix="/v1/household", tags=["household"])


class HouseholdUpsertRequest(BaseModel):
    region_code: str = "delhi_ncr"
    lat: float = Field(28.6315, ge=-90.0, le=90.0)
    lng: float = Field(77.2167, ge=-180.0, le=180.0)
    home_type: str = "apartment"
    has_children: bool = False
    parental_consent_granted: bool = False
    has_elderly: bool = False
    opt_in_health_flags: dict[str, bool] = {}
    has_purifier: bool = False
    cooking_fuel: str = "lpg"
    commute_mode: str = "car_petrol"
    commute_km_roundtrip: float = Field(16.0, ge=0.0, le=200.0)
    alert_aqi_threshold: int = Field(250, ge=50, le=500)
    quiet_hours_start: int = Field(22, ge=0, le=23)
    quiet_hours_end: int = Field(7, ge=0, le=23)
    consent_accepted: bool = True


@router.put("")
async def upsert_household(
    req: HouseholdUpsertRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    if not req.consent_accepted:
        raise HTTPException(status_code=400, detail="Explicit DPDP consent is required.")
    if req.has_children and not req.parental_consent_granted:
        raise HTTPException(
            status_code=400,
            detail="Parental consent is required before storing children's household band (DPDP Act 2023).",
        )

    # Data minimisation: store H3 Res-8 cell only, never exact GPS coordinates
    h3_cell, _, _ = snap_to_h3_cell(req.lat, req.lng)
    encrypted_health = HealthFieldEncryptor().encrypt_flags(req.opt_in_health_flags)

    async with session.begin():
        await set_rls_user_context(session, user.uid)

        await session.execute(
            text("INSERT INTO users (id) VALUES (:uid) ON CONFLICT (id) DO NOTHING"),
            {"uid": user.uid},
        )

        # Under RLS, this query can only ever see the authenticated user's own household
        existing = await session.execute(text("SELECT id FROM households LIMIT 1"))
        row = existing.first()

        if row:
            household_id = row.id
            await session.execute(
                text(
                    "UPDATE households SET region_code = :region_code, h3_cell = :h3_cell "
                    "WHERE id = :hid"
                ),
                {"region_code": req.region_code, "h3_cell": h3_cell, "hid": household_id},
            )
        else:
            inserted = await session.execute(
                text(
                    "INSERT INTO households (user_id, region_code, h3_cell) "
                    "VALUES (:uid, :region_code, :h3_cell) RETURNING id"
                ),
                {"uid": user.uid, "region_code": req.region_code, "h3_cell": h3_cell},
            )
            household_id = inserted.scalar_one()

        # Replace member bands for this household
        await session.execute(
            text("DELETE FROM household_members WHERE household_id = :hid"),
            {"hid": household_id},
        )
        member_bands: list[tuple[str, bytes | None, bool]] = [("adult", encrypted_health, False)]
        if req.has_children:
            member_bands.append(("child", None, req.parental_consent_granted))
        if req.has_elderly:
            member_bands.append(("elderly", None, False))

        for age_band, flags_bytes, parental in member_bands:
            await session.execute(
                text(
                    "INSERT INTO household_members "
                    "(user_id, household_id, age_band, health_flags_encrypted, parental_consent) "
                    "VALUES (:uid, :hid, :age_band, :flags, :parental)"
                ),
                {
                    "uid": user.uid,
                    "hid": household_id,
                    "age_band": age_band,
                    "flags": flags_bytes,
                    "parental": parental,
                },
            )

        await session.execute(
            text(
                "INSERT INTO home_profile (household_id, user_id, home_type, cooking_fuel, has_purifier) "
                "VALUES (:hid, :uid, :home_type, :cooking_fuel, :has_purifier) "
                "ON CONFLICT (household_id) DO UPDATE SET "
                "home_type = EXCLUDED.home_type, cooking_fuel = EXCLUDED.cooking_fuel, "
                "has_purifier = EXCLUDED.has_purifier"
            ),
            {
                "hid": household_id,
                "uid": user.uid,
                "home_type": req.home_type,
                "cooking_fuel": req.cooking_fuel,
                "has_purifier": req.has_purifier,
            },
        )

        await session.execute(
            text(
                "INSERT INTO commute_profile (household_id, user_id, mode, roundtrip_km) "
                "VALUES (:hid, :uid, :mode, :km) "
                "ON CONFLICT (household_id) DO UPDATE SET "
                "mode = EXCLUDED.mode, roundtrip_km = EXCLUDED.roundtrip_km"
            ),
            {
                "hid": household_id,
                "uid": user.uid,
                "mode": req.commute_mode,
                "km": req.commute_km_roundtrip,
            },
        )

        await session.execute(
            text(
                "INSERT INTO alert_preferences "
                "(household_id, user_id, aqi_threshold, quiet_start_hour, quiet_end_hour) "
                "VALUES (:hid, :uid, :threshold, :q_start, :q_end) "
                "ON CONFLICT (household_id) DO UPDATE SET "
                "aqi_threshold = EXCLUDED.aqi_threshold, "
                "quiet_start_hour = EXCLUDED.quiet_start_hour, "
                "quiet_end_hour = EXCLUDED.quiet_end_hour"
            ),
            {
                "hid": household_id,
                "uid": user.uid,
                "threshold": req.alert_aqi_threshold,
                "q_start": req.quiet_hours_start,
                "q_end": req.quiet_hours_end,
            },
        )

        await session.execute(
            text("INSERT INTO consents (user_id, purpose, granted) VALUES (:uid, :purpose, :granted)"),
            {"uid": user.uid, "purpose": "household_profile", "granted": req.consent_accepted},
        )
        if req.has_children:
            await session.execute(
                text("INSERT INTO consents (user_id, purpose, granted) VALUES (:uid, :purpose, :granted)"),
                {"uid": user.uid, "purpose": "parental_consent", "granted": req.parental_consent_granted},
            )

    return {
        "status": "saved",
        "household_id": str(household_id),
        "h3_cell": h3_cell,
        "health_flags_encrypted": True,
    }


@router.get("/export")
async def export_my_data(
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """DPDP Act right to access/export all stored household data (isolated via Postgres RLS)."""
    encryptor = HealthFieldEncryptor()

    async with session.begin():
        await set_rls_user_context(session, user.uid)

        hh = (await session.execute(text("SELECT id, region_code, h3_cell, created_at FROM households LIMIT 1"))).mappings().first()
        if not hh:
            return {"uid": user.uid, "data": None}

        members = (await session.execute(text("SELECT age_band, health_flags_encrypted, parental_consent FROM household_members"))).mappings().all()
        home = (await session.execute(text("SELECT home_type, cooking_fuel, has_purifier FROM home_profile LIMIT 1"))).mappings().first()
        commute = (await session.execute(text("SELECT mode, roundtrip_km FROM commute_profile LIMIT 1"))).mappings().first()
        alerts = (await session.execute(text("SELECT aqi_threshold, quiet_start_hour, quiet_end_hour, alerts_enabled FROM alert_preferences LIMIT 1"))).mappings().first()
        consents = (await session.execute(text("SELECT purpose, granted, recorded_at FROM consents ORDER BY recorded_at DESC"))).mappings().all()

    decrypted_flags: dict[str, bool] = {}
    age_bands: list[str] = []
    parental_consent = False
    for m in members:
        age_bands.append(str(m["age_band"]))
        if m["parental_consent"]:
            parental_consent = True
        if m["health_flags_encrypted"]:
            decrypted_flags = encryptor.decrypt_flags(bytes(m["health_flags_encrypted"]))

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "data": {
            "uid": user.uid,
            "household_id": str(hh["id"]),
            "region_code": hh["region_code"],
            "h3_cell": hh["h3_cell"],
            "member_bands": age_bands,
            "parental_consent_granted": parental_consent,
            "opt_in_health_flags": decrypted_flags,
            "home_profile": dict(home) if home else None,
            "commute_profile": dict(commute) if commute else None,
            "alert_preferences": dict(alerts) if alerts else None,
            "consents": [
                {
                    "purpose": c["purpose"],
                    "granted": c["granted"],
                    "recorded_at": c["recorded_at"].isoformat(),
                }
                for c in consents
            ],
        },
    }


@router.delete("")
async def delete_my_data(
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """DPDP Act one-tap right to erasure (cascades across all household tables)."""
    async with session.begin():
        await set_rls_user_context(session, user.uid)
        result = await session.execute(
            text("DELETE FROM users WHERE id = :uid"),
            {"uid": user.uid},
        )
    return {"status": "deleted", "rows_removed": getattr(result, "rowcount", 0) or 0}

class PushTokenPayload(BaseModel):
    expo_push_token: str


@router.put("/push-token")
async def save_push_token(
    payload: PushTokenPayload,
    user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    if not payload.expo_push_token.startswith("ExponentPushToken["):
        raise HTTPException(status_code=400, detail="Invalid Expo push token format.")

    await set_rls_user_context(session, user.uid)

    result = await session.execute(
        text(
            """
            UPDATE households
            SET expo_push_token = :token,
                push_token_updated_at = :updated_at
            RETURNING id
            """
        ),
        {
            "token": payload.expo_push_token,
            "updated_at": datetime.now(UTC),
        },
    )
    row = result.fetchone()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Household not found. Save your household profile first.",
        )

    await session.commit()
    return {"status": "saved", "household_id": str(row.id)}