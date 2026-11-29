from vayu_engine.aqi import calculate_indian_aqi, calculate_sub_index, who_pm25_ratio
from vayu_engine.models import AQICategory


def test_cpcb_pm25_hand_calculated():
    # PM2.5 = 30 -> AQI 50 (Good)
    assert calculate_sub_index("pm25", 30.0) == 50
    # PM2.5 = 75 -> midpoint of 60-90 -> AQI 150 or 151
    assert calculate_sub_index("pm25", 75.0) in (150, 151)
    # PM2.5 = 250 -> AQI 400 (Very Poor)
    assert calculate_sub_index("pm25", 250.0) == 400


def test_dominant_pollutant_selection():
    aqi, cat, dom = calculate_indian_aqi(pm25=260.0, pm10=120.0, no2=45.0)
    assert aqi >= 405
    assert cat == AQICategory.SEVERE
    assert dom == "PM25"


def test_who_ratio():
    assert who_pm25_ratio(150.0) == 10.0
