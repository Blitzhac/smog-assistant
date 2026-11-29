"""Configuration-driven city registry: adding a new city requires zero engine changes."""

from __future__ import annotations

from dataclasses import dataclass

from .delhi import DELHI_NCR_SEED_LOCATIONS


@dataclass(frozen=True)
class RegionConfig:
    code: str
    display_name: str
    default_lat: float
    default_lng: float
    has_grap: bool
    seed_locations: list[dict[str, object]]


REGIONS: dict[str, RegionConfig] = {
    "delhi_ncr": RegionConfig(
        code="delhi_ncr",
        display_name="Delhi NCR",
        default_lat=28.6315,
        default_lng=77.2167,
        has_grap=True,
        seed_locations=DELHI_NCR_SEED_LOCATIONS,
    ),
    "mumbai": RegionConfig(
        code="mumbai",
        display_name="Mumbai",
        default_lat=19.0760,
        default_lng=72.8777,
        has_grap=False,
        seed_locations=[{"name": "BKC", "lat": 19.0653, "lng": 72.8680}],
    ),
    "bengaluru": RegionConfig(
        code="bengaluru",
        display_name="Bengaluru",
        default_lat=12.9716,
        default_lng=77.5946,
        has_grap=False,
        seed_locations=[{"name": "Indiranagar", "lat": 12.9784, "lng": 77.6408}],
    ),
    "kochi": RegionConfig(
        code="kochi",
        display_name="Kochi",
        default_lat=9.9312,
        default_lng=76.2673,
        has_grap=False,
        seed_locations=[{"name": "Kakkanad", "lat": 10.0159, "lng": 76.3419}],
    ),
    "chennai": RegionConfig(
        code="chennai",
        display_name="Chennai",
        default_lat=13.0827,
        default_lng=80.2707,
        has_grap=False,
        seed_locations=[{"name": "T. Nagar", "lat": 13.0418, "lng": 80.2341}],
    ),
    "kolkata": RegionConfig(
        code="kolkata",
        display_name="Kolkata",
        default_lat=22.5726,
        default_lng=88.3639,
        has_grap=False,
        seed_locations=[{"name": "Park Street", "lat": 22.5513, "lng": 88.3518}],
    ),
}


def get_region(code: str) -> RegionConfig:
    return REGIONS.get(code, REGIONS["delhi_ncr"])
