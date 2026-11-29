from vayu_engine.emissions import calc_commute_emissions_saved
from vayu_engine.models import CommuteMode


def test_petrol_car_to_metro_savings():
    res = calc_commute_emissions_saved(CommuteMode.CAR_PETROL, CommuteMode.METRO, roundtrip_km=20.0, workdays_per_week=5)
    assert res.weekly_co2e_saved_kg.low <= res.weekly_co2e_saved_kg.mid <= res.weekly_co2e_saved_kg.high
    assert res.weekly_co2e_saved_kg.mid > 10.0
    assert "Collective impact" in res.framing_note
