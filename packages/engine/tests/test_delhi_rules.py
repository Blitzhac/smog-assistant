from datetime import date

from vayu_engine.regions.delhi import evaluate_delhi_grap


def test_grap_stages_and_stubble_season():
    res = evaluate_delhi_grap(460, today=date(2026, 11, 15))
    assert res.stage == "GRAP Stage IV"
    assert res.stubble_season is True
    assert any("Stubble-burning" in n for n in res.notes)

    res_summer = evaluate_delhi_grap(150, today=date(2026, 5, 10))
    assert res_summer.stage is None
    assert res_summer.stubble_season is False
