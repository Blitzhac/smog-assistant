"""Official Indian CPCB National AQI breakpoints and WHO guideline comparisons."""

from __future__ import annotations

from .models import AQICategory

WHO_24H_PM25_GUIDELINE = 15.0  # ug/m3 (WHO 2021 Air Quality Guidelines)

# Official CPCB National AQI Breakpoints: (C_low, C_high, I_low, I_high)
CPCB_BREAKPOINTS: dict[str, list[tuple[float, float, int, int]]] = {
    "pm25": [
        (0.0, 30.0, 0, 50),
        (30.0, 60.0, 51, 100),
        (60.0, 90.0, 101, 200),
        (90.0, 120.0, 201, 300),
        (120.0, 250.0, 301, 400),
        (250.0, 500.0, 401, 500),
    ],
    "pm10": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 51, 100),
        (100.0, 250.0, 101, 200),
        (250.0, 350.0, 201, 300),
        (350.0, 430.0, 301, 400),
        (430.0, 600.0, 401, 500),
    ],
    "no2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 51, 100),
        (80.0, 180.0, 101, 200),
        (180.0, 280.0, 201, 300),
        (280.0, 400.0, 301, 400),
        (400.0, 800.0, 401, 500),
    ],
    "o3": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 51, 100),
        (100.0, 168.0, 101, 200),
        (168.0, 208.0, 201, 300),
        (208.0, 748.0, 301, 400),
        (748.0, 1000.0, 401, 500),
    ],
    "so2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 51, 100),
        (80.0, 380.0, 101, 200),
        (380.0, 800.0, 201, 300),
        (800.0, 1600.0, 301, 400),
        (1600.0, 2000.0, 401, 500),
    ],
}


def calculate_sub_index(pollutant: str, concentration: float) -> int:
    """Linear interpolation across CPCB breakpoint bands."""
    if concentration < 0:
        raise ValueError(f"Negative concentration for {pollutant}: {concentration}")

    bands = CPCB_BREAKPOINTS.get(pollutant)
    if not bands:
        raise ValueError(f"Unsupported pollutant: {pollutant}")

    for c_low, c_high, i_low, i_high in bands:
        if concentration <= c_high:
            if c_high == c_low:
                return i_low
            sub = ((i_high - i_low) / (c_high - c_low)) * (concentration - c_low) + i_low
            return round(sub)

    # Beyond top CPCB band (>500): continue linear slope above 500 for severe Delhi episodes
    c_low, c_high, i_low, i_high = bands[-1]
    slope = (i_high - i_low) / (c_high - c_low)
    return min(999, round(i_high + slope * (concentration - c_high)))


def categorize_aqi(aqi: int) -> AQICategory:
    if aqi <= 50:
        return AQICategory.GOOD
    if aqi <= 100:
        return AQICategory.SATISFACTORY
    if aqi <= 200:
        return AQICategory.MODERATE
    if aqi <= 300:
        return AQICategory.POOR
    if aqi <= 400:
        return AQICategory.VERY_POOR
    return AQICategory.SEVERE


def calculate_indian_aqi(
    pm25: float,
    pm10: float | None = None,
    no2: float | None = None,
    o3: float | None = None,
    so2: float | None = None,
) -> tuple[int, AQICategory, str]:
    """Return (AQI, Category, Dominant Pollutant) using CPCB max-sub-index rule."""
    pollutants: dict[str, float | None] = {
        "pm25": pm25,
        "pm10": pm10,
        "no2": no2,
        "o3": o3,
        "so2": so2,
    }
    sub_indices: dict[str, int] = {}
    for name, val in pollutants.items():
        if val is not None and val >= 0:
            sub_indices[name] = calculate_sub_index(name, val)

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    aqi = sub_indices[dominant]
    return aqi, categorize_aqi(aqi), dominant.upper()


def who_pm25_ratio(pm25: float) -> float:
    """Return ratio vs WHO 24-hour PM2.5 guideline (15 ug/m3)."""
    if pm25 < 0:
        raise ValueError("PM2.5 cannot be negative")
    return round(pm25 / WHO_24H_PM25_GUIDELINE, 1)
