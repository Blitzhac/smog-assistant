from vayu_engine.models import AirReading, HouseholdProfile
from vayu_engine.recommender import build_daily_plan


def test_free_actions_ranked_first_and_deterministic():
    reading = AirReading(region_code="delhi_ncr", h3_cell="883da1159bfffff", pm25=240.0, pm10=320.0)
    profile = HouseholdProfile(has_children=True, has_purifier=False)
    p1 = build_daily_plan(reading, profile)
    p2 = build_daily_plan(reading, profile)
    assert p1.to_dict() == p2.to_dict()
    assert p1.indoor_actions[0].cost_tier == "free"
    assert p1.grap_stage == "GRAP Stage II"
