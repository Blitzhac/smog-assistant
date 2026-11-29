"""Cited emission-factor table with low-high ranges and honest collective framing."""

from __future__ import annotations

from dataclasses import dataclass

from .models import CommuteMode, EmissionResult, NumberRange


@dataclass(frozen=True)
class EmissionFactor:
    co2e_g_per_km: tuple[float, float, float]  # low, mid, high
    pm25_mg_per_km: tuple[float, float, float] # tailpipe + brake/tyre wear
    source: str


# Sources: India GHG Program (WRI India), ARAI, TERI Delhi NCR urban mobility studies
EMISSION_FACTORS: dict[CommuteMode, EmissionFactor] = {
    CommuteMode.CAR_PETROL: EmissionFactor(
        co2e_g_per_km=(135.0, 170.0, 215.0),
        pm25_mg_per_km=(18.0, 28.0, 42.0),
        source="India GHG Program / ARAI (BS-IV/VI petrol passenger car, solo occupancy)",
    ),
    CommuteMode.CAR_DIESEL: EmissionFactor(
        co2e_g_per_km=(145.0, 185.0, 230.0),
        pm25_mg_per_km=(35.0, 58.0, 90.0),
        source="India GHG Program / TERI (diesel passenger car, urban stop-go)",
    ),
    CommuteMode.TWO_WHEELER: EmissionFactor(
        co2e_g_per_km=(35.0, 48.0, 65.0),
        pm25_mg_per_km=(12.0, 20.0, 32.0),
        source="India GHG Program (petrol 2-wheeler)",
    ),
    CommuteMode.AUTO_CNG: EmissionFactor(
        co2e_g_per_km=(55.0, 72.0, 95.0),
        pm25_mg_per_km=(8.0, 14.0, 22.0),
        source="TERI Delhi NCR CNG 3-wheeler per passenger-km",
    ),
    CommuteMode.BUS_CNG: EmissionFactor(
        co2e_g_per_km=(20.0, 30.0, 45.0),
        pm25_mg_per_km=(3.0, 5.5, 9.0),
        source="India GHG Program (DTC/urban CNG bus per passenger-km)",
    ),
    CommuteMode.METRO: EmissionFactor(
        co2e_g_per_km=(14.0, 24.0, 36.0),
        pm25_mg_per_km=(0.5, 1.5, 3.0),
        source="DMRC / CEA grid factor per passenger-km",
    ),
    CommuteMode.WALK_CYCLE: EmissionFactor(
        co2e_g_per_km=(0.0, 0.0, 0.0),
        pm25_mg_per_km=(0.0, 0.0, 0.0),
        source="Zero tailpipe emissions",
    ),
    CommuteMode.WFH: EmissionFactor(
        co2e_g_per_km=(0.0, 0.0, 0.0),
        pm25_mg_per_km=(0.0, 0.0, 0.0),
        source="Zero commute emissions",
    ),
}


def calc_commute_emissions_saved(
    from_mode: CommuteMode,
    to_mode: CommuteMode,
    roundtrip_km: float,
    workdays_per_week: int = 5,
) -> EmissionResult:
    """Calculate weekly CO2e (kg) and PM2.5 (g) avoided by switching commute mode."""
    weekly_km = max(0.0, roundtrip_km) * max(1, workdays_per_week)
    f_from = EMISSION_FACTORS[from_mode]
    f_to = EMISSION_FACTORS[to_mode]

    co2_low = max(0.0, round((f_from.co2e_g_per_km[0] - f_to.co2e_g_per_km[2]) * weekly_km / 1000, 2))
    co2_mid = max(0.0, round((f_from.co2e_g_per_km[1] - f_to.co2e_g_per_km[1]) * weekly_km / 1000, 2))
    co2_high = max(co2_mid, round((f_from.co2e_g_per_km[2] - f_to.co2e_g_per_km[0]) * weekly_km / 1000, 2))

    pm_low = max(0.0, round((f_from.pm25_mg_per_km[0] - f_to.pm25_mg_per_km[2]) * weekly_km / 1000, 2))
    pm_mid = max(0.0, round((f_from.pm25_mg_per_km[1] - f_to.pm25_mg_per_km[1]) * weekly_km / 1000, 2))
    pm_high = max(pm_mid, round((f_from.pm25_mg_per_km[2] - f_to.pm25_mg_per_km[0]) * weekly_km / 1000, 2))

    return EmissionResult(
        weekly_co2e_saved_kg=NumberRange(low=co2_low, mid=co2_mid, high=co2_high, unit="kg CO2e/week"),
        weekly_pm25_avoided_g=NumberRange(low=pm_low, mid=pm_mid, high=pm_high, unit="g PM2.5/week"),
        from_mode=from_mode.value,
        to_mode=to_mode.value,
        formula="Avoided = (EF_current - EF_alternative) * Roundtrip_km * Workdays",
        assumptions=[
            f"Weekly distance: {weekly_km:.1f} km ({roundtrip_km:.1f} km/day x {workdays_per_week} days).",
            f"Current mode source: {f_from.source}.",
            f"Alternative mode source: {f_to.source}.",
        ],
        framing_note=(
            "Collective impact: one household switching makes a tiny individual dent in citywide smog, "
            "but scales meaningfully across neighbourhoods, schools, and RWAs."
        ),
    )
