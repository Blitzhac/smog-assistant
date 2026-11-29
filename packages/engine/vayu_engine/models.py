from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class AQICategory(str, Enum):
    GOOD = "Good"
    SATISFACTORY = "Satisfactory"
    MODERATE = "Moderate"
    POOR = "Poor"
    VERY_POOR = "Very Poor"
    SEVERE = "Severe"


class MaskType(str, Enum):
    NONE = "none"
    CLOTH = "cloth"
    SURGICAL = "surgical"
    N95 = "n95"


class CommuteMode(str, Enum):
    CAR_PETROL = "car_petrol"
    CAR_DIESEL = "car_diesel"
    TWO_WHEELER = "two_wheeler"
    AUTO_CNG = "auto_cng"
    METRO = "metro"
    BUS_CNG = "bus_cng"
    WALK_CYCLE = "walk_cycle"
    WFH = "wfh"


class CookingFuel(str, Enum):
    LPG = "lpg"
    PNG = "png"
    INDUCTION = "induction"
    BIOMASS_WOOD = "biomass_wood"


@dataclass(frozen=True)
class NumberRange:
    low: float
    mid: float
    high: float
    unit: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AirReading:
    region_code: str
    h3_cell: str
    pm25: float
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    co: float | None = None
    so2: float | None = None
    source: str = "open-meteo"
    age_minutes: int = 0
    is_stale: bool = False
    disagreement_flag: bool = False


@dataclass(frozen=True)
class ForecastSlot:
    hour_iso: str
    local_hour: int
    pm25: float
    aqi: int


@dataclass(frozen=True)
class HouseholdProfile:
    region_code: str = "delhi_ncr"
    has_children: bool = False
    has_elderly: bool = False
    has_respiratory_condition: bool = False
    has_purifier: bool = False
    cooking_fuel: CookingFuel = CookingFuel.LPG
    commute_mode: CommuteMode = CommuteMode.CAR_PETROL
    commute_km_roundtrip: float = 16.0
    hours_outdoors: float = 2.0
    mask_type: MaskType = MaskType.NONE
    window_ventilation_open: bool = True

    @property
    def is_sensitive_household(self) -> bool:
        return self.has_children or self.has_elderly or self.has_respiratory_condition


@dataclass(frozen=True)
class ExposureResult:
    inhaled_pm25_ug: NumberRange
    indoor_pm25_ug_m3: NumberRange
    formula: str
    assumptions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "inhaled_pm25_ug": self.inhaled_pm25_ug.to_dict(),
            "indoor_pm25_ug_m3": self.indoor_pm25_ug_m3.to_dict(),
            "formula": self.formula,
            "assumptions": list(self.assumptions),
        }


@dataclass(frozen=True)
class EmissionResult:
    weekly_co2e_saved_kg: NumberRange
    weekly_pm25_avoided_g: NumberRange
    from_mode: str
    to_mode: str
    formula: str
    assumptions: list[str]
    framing_note: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "weekly_co2e_saved_kg": self.weekly_co2e_saved_kg.to_dict(),
            "weekly_pm25_avoided_g": self.weekly_pm25_avoided_g.to_dict(),
            "from_mode": self.from_mode,
            "to_mode": self.to_mode,
            "formula": self.formula,
            "assumptions": list(self.assumptions),
            "framing_note": self.framing_note,
        }


@dataclass(frozen=True)
class ActionItem:
    id: str
    category: str
    title: str
    detail: str
    cost_tier: str  # "free", "low", "medium", "high"
    effort: str     # "low", "medium", "high"
    exposure_reduction_pct: NumberRange | None = None
    citation: str = "CPCB / WHO"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "title": self.title,
            "detail": self.detail,
            "cost_tier": self.cost_tier,
            "effort": self.effort,
            "exposure_reduction_pct": (
                self.exposure_reduction_pct.to_dict()
                if self.exposure_reduction_pct
                else None
            ),
            "citation": self.citation,
        }


@dataclass(frozen=True)
class DailyPlan:
    aqi: int
    category: AQICategory
    dominant_pollutant: str
    who_pm25_ratio: float
    source: str
    age_minutes: int
    is_stale: bool
    grap_stage: str | None
    grap_notes: list[str]
    best_outdoor_window: str
    mask_advice: str
    school_and_outdoor_guidance: str
    indoor_actions: list[ActionItem]
    commute_options: list[ActionItem]
    baseline_exposure: ExposureResult
    improved_exposure: ExposureResult
    exposure_reduction_pct: NumberRange
    commute_emissions: EmissionResult | None
    disclaimers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "aqi": self.aqi,
            "category": self.category.value,
            "dominant_pollutant": self.dominant_pollutant,
            "who_pm25_ratio": self.who_pm25_ratio,
            "source": self.source,
            "age_minutes": self.age_minutes,
            "is_stale": self.is_stale,
            "grap_stage": self.grap_stage,
            "grap_notes": list(self.grap_notes),
            "best_outdoor_window": self.best_outdoor_window,
            "mask_advice": self.mask_advice,
            "school_and_outdoor_guidance": self.school_and_outdoor_guidance,
            "indoor_actions": [a.to_dict() for a in self.indoor_actions],
            "commute_options": [a.to_dict() for a in self.commute_options],
            "baseline_exposure": self.baseline_exposure.to_dict(),
            "improved_exposure": self.improved_exposure.to_dict(),
            "exposure_reduction_pct": self.exposure_reduction_pct.to_dict(),
            "commute_emissions": (
                self.commute_emissions.to_dict() if self.commute_emissions else None
            ),
            "disclaimers": list(self.disclaimers),
        }
