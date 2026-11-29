"""Personal inhaled PM2.5 exposure model with explicit low/mid/high ranges."""

from __future__ import annotations

from .models import CookingFuel, ExposureResult, HouseholdProfile, MaskType, NumberRange

# Mask filtration efficiency ranges (real-world fit factor included, not lab max)
MASK_PASS_THROUGH: dict[MaskType, tuple[float, float, float]] = {
    MaskType.NONE: (1.0, 1.0, 1.0),
    MaskType.CLOTH: (0.70, 0.80, 0.90),       # 10-30% reduction
    MaskType.SURGICAL: (0.45, 0.60, 0.75),    # 25-55% reduction
    MaskType.N95: (0.10, 0.18, 0.30),         # 70-90% real-world fit reduction
}

# Indoor infiltration ratio (indoor / outdoor PM2.5)
INFILTRATION_OPEN_WINDOWS = (0.65, 0.78, 0.90)
INFILTRATION_CLOSED_WINDOWS = (0.40, 0.55, 0.70)

# HEPA purifier reduction multiplier on indoor concentration
PURIFIER_MULTIPLIER = (0.30, 0.45, 0.60)  # 40-70% indoor PM2.5 reduction

# Cooking spike added to 24h indoor average (ug/m3 equivalent)
COOKING_INDOOR_ADD_UG_M3: dict[CookingFuel, tuple[float, float, float]] = {
    CookingFuel.INDUCTION: (1.0, 2.0, 4.0),
    CookingFuel.PNG: (3.0, 6.0, 10.0),
    CookingFuel.LPG: (4.0, 8.0, 14.0),
    CookingFuel.BIOMASS_WOOD: (35.0, 65.0, 110.0),
}


def _breathing_rate_m3_per_hr(profile: HouseholdProfile) -> tuple[float, float]:
    """Return (indoor_rate, outdoor_rate) in m3/hour."""
    # Adult resting ~0.45 m3/hr indoors, light walking ~0.95 m3/hr outdoors
    indoor = 0.45
    outdoor = 0.95
    if profile.has_children:
        # Children have higher ventilation rate per kg body weight; use household representative
        outdoor = 1.05
    return indoor, outdoor


def calc_daily_exposure(outdoor_pm25: float, profile: HouseholdProfile) -> ExposureResult:
    """Calculate 24-hour inhaled PM2.5 dose (ug/day) as a low-mid-high range."""
    hrs_out = max(0.0, min(24.0, profile.hours_outdoors))
    hrs_in = 24.0 - hrs_out

    infil = (
        INFILTRATION_OPEN_WINDOWS
        if profile.window_ventilation_open
        else INFILTRATION_CLOSED_WINDOWS
    )
    purifier = PURIFIER_MULTIPLIER if profile.has_purifier else (1.0, 1.0, 1.0)
    cooking_add = COOKING_INDOOR_ADD_UG_M3[profile.cooking_fuel]
    mask_pass = MASK_PASS_THROUGH[profile.mask_type]
    rate_in, rate_out = _breathing_rate_m3_per_hr(profile)

    # Low = best-case protection, High = worst-case infiltration/fit
    indoor_low = round(outdoor_pm25 * infil[0] * purifier[0] + cooking_add[0], 1)
    indoor_mid = round(outdoor_pm25 * infil[1] * purifier[1] + cooking_add[1], 1)
    indoor_high = round(outdoor_pm25 * infil[2] * purifier[2] + cooking_add[2], 1)

    dose_low = round(
        (indoor_low * rate_in * hrs_in) + (outdoor_pm25 * mask_pass[0] * rate_out * hrs_out),
        1,
    )
    dose_mid = round(
        (indoor_mid * rate_in * hrs_in) + (outdoor_pm25 * mask_pass[1] * rate_out * hrs_out),
        1,
    )
    dose_high = round(
        (indoor_high * rate_in * hrs_in) + (outdoor_pm25 * mask_pass[2] * rate_out * hrs_out),
        1,
    )

    assumptions = [
        f"Outdoor PM2.5 = {outdoor_pm25:.1f} ug/m3; {hrs_out:.1f}h outdoors, {hrs_in:.1f}h indoors.",
        f"Breathing rates: {rate_in} m3/h indoors (rest), {rate_out} m3/h outdoors (light activity).",
        f"Window infiltration factor: {infil[0]}-{infil[2]} ({'open' if profile.window_ventilation_open else 'closed/sealed'}).",
        f"Mask pass-through ({profile.mask_type.value}): {int(mask_pass[0]*100)}-{int(mask_pass[2]*100)}%.",
        f"Purifier active: {'Yes (40-70% indoor reduction)' if profile.has_purifier else 'No'}.",
        f"Cooking fuel ({profile.cooking_fuel.value}): +{cooking_add[0]}-{cooking_add[2]} ug/m3 indoor contribution.",
    ]

    return ExposureResult(
        inhaled_pm25_ug=NumberRange(low=dose_low, mid=dose_mid, high=dose_high, unit="ug/day"),
        indoor_pm25_ug_m3=NumberRange(low=indoor_low, mid=indoor_mid, high=indoor_high, unit="ug/m3"),
        formula="Dose = (C_in * BR_in * T_in) + (C_out * MaskPass * BR_out * T_out)",
        assumptions=assumptions,
    )


def compare_exposure(baseline: ExposureResult, improved: ExposureResult) -> NumberRange:
    """Return percentage reduction in daily inhaled PM2.5 dose as a range."""
    if baseline.inhaled_pm25_ug.mid <= 0:
        return NumberRange(low=0.0, mid=0.0, high=0.0, unit="%")

    pct_mid = max(
        0.0,
        round((1 - improved.inhaled_pm25_ug.mid / baseline.inhaled_pm25_ug.mid) * 100, 1),
    )
    pct_low = max(
        0.0,
        round((1 - improved.inhaled_pm25_ug.high / max(1e-6, baseline.inhaled_pm25_ug.high)) * 100, 1),
    )
    pct_high = max(
        pct_low,
        round((1 - improved.inhaled_pm25_ug.low / max(1e-6, baseline.inhaled_pm25_ug.low)) * 100, 1),
    )
    return NumberRange(
        low=min(pct_low, pct_mid),
        mid=pct_mid,
        high=max(pct_high, pct_mid),
        unit="%",
    )
