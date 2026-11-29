"""Pure Python deterministic air-quality, exposure, emissions, and planning engine.

Zero network calls, zero database access, 100% deterministic outputs with formulas and ranges.
"""

from .aqi import calculate_indian_aqi, calculate_sub_index, who_pm25_ratio
from .emissions import EMISSION_FACTORS, calc_commute_emissions_saved
from .exposure import calc_daily_exposure, compare_exposure
from .models import (
    ActionItem,
    AirReading,
    AQICategory,
    CommuteMode,
    CookingFuel,
    DailyPlan,
    EmissionResult,
    ExposureResult,
    ForecastSlot,
    HouseholdProfile,
    MaskType,
    NumberRange,
)
from .recommender import build_daily_plan
from .regions.config import REGIONS, get_region
from .regions.delhi import evaluate_delhi_grap
from .safety import (
    EmergencyCheckResult,
    anonymize_profile_for_llm,
    check_medical_emergency,
    validate_grounded_numbers,
)

__all__ = [
    "EMISSION_FACTORS",
    "REGIONS",
    "AQICategory",
    "ActionItem",
    "AirReading",
    "CommuteMode",
    "CookingFuel",
    "DailyPlan",
    "EmergencyCheckResult",
    "EmissionResult",
    "ExposureResult",
    "ForecastSlot",
    "HouseholdProfile",
    "MaskType",
    "NumberRange",
    "anonymize_profile_for_llm",
    "build_daily_plan",
    "calc_commute_emissions_saved",
    "calc_daily_exposure",
    "calculate_indian_aqi",
    "calculate_sub_index",
    "check_medical_emergency",
    "compare_exposure",
    "evaluate_delhi_grap",
    "get_region",
    "validate_grounded_numbers",
    "who_pm25_ratio",
]
