from vayu_engine.models import HouseholdProfile
from vayu_engine.safety import (
    anonymize_profile_for_llm,
    check_medical_emergency,
    strip_pii,
    validate_grounded_numbers,
)


def test_emergency_routing():
    r = check_medical_emergency("My father has chest pain and is struggling to breathe")
    assert r.is_emergency is True
    assert "112" in (r.message or "")


def test_pii_stripping_and_anonymizer():
    cleaned = strip_pii("Call me at +91 9876543210 or basil@example.com at 28.6315, 77.2167")
    assert "9876543210" not in cleaned
    assert "basil@example.com" not in cleaned
    assert "28.6315" not in cleaned
    anon = anonymize_profile_for_llm(HouseholdProfile(has_children=True, has_elderly=True))
    assert "young child" in anon and "elderly member" in anon


def test_number_grounding():
    ungrounded = validate_grounded_numbers("Today AQI is 312 and you save 999 kg.", {312.0})
    assert 999.0 in ungrounded
    assert 312.0 not in ungrounded
