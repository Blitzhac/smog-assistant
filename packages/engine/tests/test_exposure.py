from dataclasses import replace

from vayu_engine.exposure import calc_daily_exposure, compare_exposure
from vayu_engine.models import HouseholdProfile, MaskType


def test_n95_and_closed_windows_reduce_exposure():
    base_profile = HouseholdProfile(hours_outdoors=3.0, mask_type=MaskType.NONE, window_ventilation_open=True)
    better_profile = replace(base_profile, mask_type=MaskType.N95, window_ventilation_open=False)

    base = calc_daily_exposure(220.0, base_profile)
    better = calc_daily_exposure(220.0, better_profile)

    assert base.inhaled_pm25_ug.low <= base.inhaled_pm25_ug.mid <= base.inhaled_pm25_ug.high
    assert better.inhaled_pm25_ug.mid < base.inhaled_pm25_ug.mid
    pct = compare_exposure(base, better)
    assert pct.mid > 25.0
