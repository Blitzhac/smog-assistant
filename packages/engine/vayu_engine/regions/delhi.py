"""Delhi NCR Region Rule Pack: CAQM GRAP Stages I-IV & Stubble-Burning Season Logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class GRAPEvaluation:
    stage: str | None
    notes: list[str]
    stubble_season: bool


# Seed grid coordinates across Delhi NCR for scheduled ARQ ingestion
DELHI_NCR_SEED_LOCATIONS: list[dict[str, object]] = [
    {"name": "Anand Vihar", "lat": 28.6469, "lng": 77.3164},
    {"name": "Connaught Place", "lat": 28.6315, "lng": 77.2167},
    {"name": "RK Puram", "lat": 28.5660, "lng": 77.1767},
    {"name": "Dwarka Sector 8", "lat": 28.5710, "lng": 77.0719},
    {"name": "Rohini", "lat": 28.7325, "lng": 77.1199},
    {"name": "Noida Sector 62", "lat": 28.6279, "lng": 77.3649},
    {"name": "Gurugram DLF Phase 2", "lat": 28.4889, "lng": 77.0878},
    {"name": "Faridabad Sector 16A", "lat": 28.4089, "lng": 77.3178},
]


def is_stubble_burning_season(today: date | None = None) -> bool:
    """Peak north-Indian crop residue burning window: Oct 15 to Nov 30."""
    d = today or date.today()
    return (d.month == 10 and d.day >= 15) or (d.month == 11)


def evaluate_delhi_grap(aqi: int, today: date | None = None) -> GRAPEvaluation:
    """Map AQI to CAQM Delhi-NCR Graded Response Action Plan (GRAP) stage."""
    stubble = is_stubble_burning_season(today)
    notes: list[str] = []

    if stubble:
        notes.append(
            "Stubble-burning season active (Oct 15-Nov 30): late-night/early-morning PM2.5 inversions spike sharply."
        )

    if aqi <= 200:
        return GRAPEvaluation(stage=None, notes=notes, stubble_season=stubble)

    if aqi <= 300:
        notes.append("GRAP Stage I (Poor, AQI 201-300): anti-smog dust controls and PUC checks active.")
        return GRAPEvaluation(stage="GRAP Stage I", notes=notes, stubble_season=stubble)

    if aqi <= 400:
        notes.append("GRAP Stage II (Very Poor, AQI 301-400): diesel genset curbs; prefer Metro/CNG buses.")
        return GRAPEvaluation(stage="GRAP Stage II", notes=notes, stubble_season=stubble)

    if aqi <= 450:
        notes.append("GRAP Stage III (Severe, AQI 401-450): BS-III petrol/BS-IV diesel 4W curbs; primary schools may shift hybrid.")
        return GRAPEvaluation(stage="GRAP Stage III", notes=notes, stubble_season=stubble)

    notes.append("GRAP Stage IV (Severe+, AQI >450): emergency school closures/online mode and WFH advisories likely.")
    return GRAPEvaluation(stage="GRAP Stage IV", notes=notes, stubble_season=stubble)
