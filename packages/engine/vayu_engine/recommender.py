"""Rule-first household DailyPlan builder ranking free & low-cost actions first."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from .aqi import calculate_indian_aqi, who_pm25_ratio
from .emissions import calc_commute_emissions_saved
from .exposure import calc_daily_exposure, compare_exposure
from .models import (
    ActionItem,
    AirReading,
    CommuteMode,
    CookingFuel,
    DailyPlan,
    ForecastSlot,
    HouseholdProfile,
    MaskType,
    NumberRange,
)
from .regions.config import get_region
from .regions.delhi import evaluate_delhi_grap


def _pick_best_outdoor_window(forecast: list[ForecastSlot], aqi: int) -> str:
    daytime = [f for f in forecast[:24] if 8 <= f.local_hour <= 18]
    if not daytime:
        if aqi > 300:
            return "13:00-15:00 (lowest inversion window; keep trips brief)"
        return "12:00-15:00 (typical midday dispersion window)"

    best_slot = min(daytime, key=lambda s: s.aqi)
    end_hr = (best_slot.local_hour + 2) % 24
    return (
        f"{best_slot.local_hour:02d}:00-{end_hr:02d}:00 "
        f"(forecast AQI ~{best_slot.aqi}, PM2.5 ~{best_slot.pm25:.0f} ug/m3)"
    )


def _mask_advice(aqi: int, sensitive: bool) -> str:
    if aqi <= 100:
        return "No mask needed for general outdoor activity."
    if aqi <= 200:
        if sensitive:
            return "Wear a well-fitted N95/KN95 mask outdoors for sensitive members (children/elderly/asthma)."
        return "Optional mask near heavy traffic; cloth masks offer minimal PM2.5 protection."
    if aqi <= 300:
        return "Wear a snug N95/FFP2 mask for any outdoor errand or commute. Avoid cloth masks."
    return "Mandatory well-fitted N95/FFP2 mask outdoors; avoid prolonged outdoor exposure altogether."


def _school_and_outdoor_guidance(aqi: int, sensitive: bool) -> str:
    if aqi <= 100:
        return "Normal outdoor play, school assemblies, and morning walks are safe."
    if aqi <= 200:
        return (
            "Reduce strenuous outdoor exercise for children, elderly, or asthma/COPD members."
            if sensitive
            else "Normal school day; move vigorous sports to midday if dusty."
        )
    if aqi <= 300:
        return "Move school PT/sports indoors; skip early-morning jogs (6-9 AM inversion peak)."
    if aqi <= 400:
        return "Cancel outdoor sports and morning assemblies; keep children and elderly indoors."
    return "Severe air emergency: avoid all outdoor exertion; check school hybrid/closure circulars."


def build_daily_plan(
    reading: AirReading,
    profile: HouseholdProfile,
    forecast: list[ForecastSlot] | None = None,
    today: date | None = None,
) -> DailyPlan:
    """Deterministically produce a complete DailyPlan with ranges, formulas, and ranked actions."""
    aqi, category, dominant = calculate_indian_aqi(
        pm25=reading.pm25,
        pm10=reading.pm10,
        no2=reading.no2,
        o3=reading.o3,
        so2=reading.so2,
    )
    who_ratio = who_pm25_ratio(reading.pm25)

    region = get_region(reading.region_code)
    grap_stage: str | None = None
    grap_notes: list[str] = []
    if region.has_grap:
        grap = evaluate_delhi_grap(aqi, today=today)
        grap_stage = grap.stage
        grap_notes = grap.notes

    # Free and low-cost actions ALWAYS ranked ahead of paid hardware
    indoor_actions: list[ActionItem] = []

    if aqi > 150:
        indoor_actions.append(
            ActionItem(
                id="seal_drafts_midday_vent",
                category="indoor",
                title="Close windows during morning/night peaks; ventilate only midday",
                detail="Keep doors/windows shut 6-10 AM and after 6 PM. Seal large door gaps with a rolled damp towel.",
                cost_tier="free",
                effort="low",
                exposure_reduction_pct=NumberRange(15.0, 28.0, 40.0, "%"),
                citation="WHO Indoor Air / ICMR",
            )
        )
        indoor_actions.append(
            ActionItem(
                id="wet_mopping",
                category="indoor",
                title="Wet-mop floors instead of dry sweeping; avoid incense/dhoop",
                detail="Dry brooms and agarbatti re-suspend fine PM2.5 indoors for hours.",
                cost_tier="free",
                effort="low",
                exposure_reduction_pct=NumberRange(5.0, 12.0, 20.0, "%"),
                citation="ICMR / CPCB",
            )
        )

    if profile.cooking_fuel == CookingFuel.BIOMASS_WOOD:
        indoor_actions.append(
            ActionItem(
                id="cooking_ventilation_fuel",
                category="indoor",
                title="Ventilate kitchen during cooking & avoid indoor wood/coal",
                detail="Biomass smoke adds 35-110 ug/m3 indoors. Cross-ventilate briefly while cooking or switch to LPG/induction if feasible.",
                cost_tier="low",
                effort="medium",
                exposure_reduction_pct=NumberRange(25.0, 40.0, 55.0, "%"),
                citation="WHO Household Energy Guidelines",
            )
        )
    else:
        indoor_actions.append(
            ActionItem(
                id="kitchen_exhaust",
                category="indoor",
                title="Run kitchen exhaust fan & cover pans during tadka/frying",
                detail="Short high-heat cooking spikes PM2.5 even on LPG/PNG; exhaust reduces trapped kitchen smoke.",
                cost_tier="free",
                effort="low",
                exposure_reduction_pct=NumberRange(5.0, 10.0, 18.0, "%"),
                citation="WHO Indoor Air",
            )
        )

    if profile.has_purifier and aqi > 150:
        indoor_actions.append(
            ActionItem(
                id="run_hepa_bedroom",
                category="indoor",
                title="Run HEPA purifier in the smallest occupied bedroom overnight",
                detail="Keep the bedroom door shut so CADR keeps up. Clean the pre-filter every 2 weeks in winter.",
                cost_tier="free",
                effort="low",
                exposure_reduction_pct=NumberRange(35.0, 50.0, 65.0, "%"),
                citation="EPA / ICMR",
            )
        )
    elif not profile.has_purifier and aqi > 250:
        indoor_actions.append(
            ActionItem(
                id="low_cost_diy_box_fan",
                category="indoor",
                title="Honest low-cost option: single clean room or DIY HEPA+fan filter",
                detail="Avoid ionizers (ozone risk) and skip indoor plants for smog removal (negligible PM2.5 effect). A basic HEPA filter taped to a box fan works better at ~1/4th cost.",
                cost_tier="low",
                effort="medium",
                exposure_reduction_pct=NumberRange(25.0, 40.0, 55.0, "%"),
                citation="Peer-reviewed Corsi-Rosenthal / EPA studies",
            )
        )

    # Commute options ranked by cost, effort, and emissions
    commute_options: list[ActionItem] = []
    target_mode: CommuteMode | None = None
    if profile.commute_mode in (CommuteMode.CAR_PETROL, CommuteMode.CAR_DIESEL, CommuteMode.TWO_WHEELER,CommuteMode.AUTO_CNG,CommuteMode.BUS_CNG,):
        target_mode = CommuteMode.METRO
        commute_options.append(
            ActionItem(
                id="switch_metro",
                category="commute",
                title="Take the Metro or AC CNG bus instead of solo private vehicle",
                detail="Cuts personal roadside exhaust intake (especially vs 2-wheeler) and lowers collective tailpipe PM2.5.",
                cost_tier="low",
                effort="medium",
                citation="DMRC / India GHG Program",
            )
        )
        commute_options.append(
            ActionItem(
                id="car_recirculate",
                category="commute",
                title="If driving, switch AC to Recirculate mode (not fresh air intake)",
                detail="Prevents direct highway exhaust from entering the cabin during traffic jams.",
                cost_tier="free",
                effort="low",
                exposure_reduction_pct=NumberRange(20.0, 35.0, 50.0, "%"),
                citation="Traffic Microenvironment Studies",
            )
        )
    else:
        commute_options.append(
            ActionItem(
                id="shift_commute_timing",
                category="commute",
                title="Avoid 7-9 AM rush-hour roadside waiting where possible",
                detail="Morning inversion traps vehicle exhaust at breathing height; wear N95 at open bus stops/platforms.",
                cost_tier="free",
                effort="low",
                citation="CPCB",
            )
        )

    # Deterministic baseline vs improved exposure
    baseline_exp = calc_daily_exposure(reading.pm25, profile)
    improved_profile = replace(
        profile,
        window_ventilation_open=False if aqi > 150 else profile.window_ventilation_open,
        mask_type=MaskType.N95 if aqi > 150 else profile.mask_type,
        hours_outdoors=min(profile.hours_outdoors, 1.0) if aqi > 300 else profile.hours_outdoors,
    )
    improved_exp = calc_daily_exposure(reading.pm25, improved_profile)
    reduction_pct = compare_exposure(baseline_exp, improved_exp)

    commute_emissions = (
        calc_commute_emissions_saved(
            from_mode=profile.commute_mode,
            to_mode=target_mode,
            roundtrip_km=profile.commute_km_roundtrip,
        )
        if target_mode is not None
        else None
    )

    disclaimers = [
        "Informational air-quality guidance only — not medical advice or a diagnosis.",
        "Every reading states its source and age; exposure and emission figures are estimates shown as ranges.",
    ]
    if reading.is_stale:
        disclaimers.append(
            f"Data freshness warning: reading is {reading.age_minutes} minutes old (>180 min). Using conservative guidance."
        )

    return DailyPlan(
        aqi=aqi,
        category=category,
        dominant_pollutant=dominant,
        who_pm25_ratio=who_ratio,
        source=reading.source,
        age_minutes=reading.age_minutes,
        is_stale=reading.is_stale,
        grap_stage=grap_stage,
        grap_notes=grap_notes,
        best_outdoor_window=_pick_best_outdoor_window(forecast or [], aqi),
        mask_advice=_mask_advice(aqi, profile.is_sensitive_household),
        school_and_outdoor_guidance=_school_and_outdoor_guidance(aqi, profile.is_sensitive_household),
        indoor_actions=indoor_actions,
        commute_options=commute_options,
        baseline_exposure=baseline_exp,
        improved_exposure=improved_exp,
        exposure_reduction_pct=reduction_pct,
        commute_emissions=commute_emissions,
        disclaimers=disclaimers,
    )
