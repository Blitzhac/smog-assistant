"""Rule-based medical safety router, privacy filter, and LLM output number validator."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import HouseholdProfile

EMERGENCY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("chest_pain", re.compile(r"\b(chest pain|chest tightness|pressure in chest)\b", re.IGNORECASE)),
    ("severe_breathlessness", re.compile(r"\b(can'?t breathe|cannot breathe|struggling to breathe|severe breathless|gasping|blue lips|turning blue)\b", re.IGNORECASE)),
    ("infant_distress", re.compile(r"\b(baby|infant|newborn).{0,35}(breathing fast|not breathing|lethargic|blue|wheezing badly)\b", re.IGNORECASE)),
    ("asthma_attack", re.compile(r"\b(asthma attack|inhaler not working|rescue inhaler failed|fainting|unconscious)\b", re.IGNORECASE)),
]

DOSAGE_OR_DIAGNOSIS_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(how many puffs|what dose|dosage|mg of|prescribe|should i take|antibiotic|steroid dose)\b", re.IGNORECASE),
    re.compile(r"\b(do i have asthma|diagnose me|is this copd|is this pneumonia)\b", re.IGNORECASE),
]

PII_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"),  # email
    re.compile(r"\b(?:\+91[-\s]?)?[6-9]\d{9}\b"),                # Indian mobile number
    re.compile(r"\b\d{2}\.\d{4,},\s*\d{2}\.\d{4,}\b"),       # exact GPS lat,lng
]


@dataclass(frozen=True)
class EmergencyCheckResult:
    is_emergency: bool
    matched_rule: str | None
    message: str | None


def check_medical_emergency(user_text: str) -> EmergencyCheckResult:
    """Run BEFORE any LLM call. Routes emergencies directly to emergency care."""
    for rule_name, pattern in EMERGENCY_PATTERNS:
        if pattern.search(user_text):
            return EmergencyCheckResult(
                is_emergency=True,
                matched_rule=rule_name,
                message=(
                    "MEDICAL EMERGENCY DETECTED: Seek urgent medical care immediately. "
                    "Call 112 (India Emergency) or 108 (Ambulance), or go to the nearest emergency room. "
                    "Do not wait for app advice."
                ),
            )
    return EmergencyCheckResult(is_emergency=False, matched_rule=None, message=None)


def is_diagnosis_or_dosage_request(user_text: str) -> bool:
    return any(p.search(user_text) for p in DOSAGE_OR_DIAGNOSIS_PATTERNS)


def strip_pii(text: str) -> str:
    """Scrub emails, phone numbers, and exact GPS coordinates before LLM or logging."""
    cleaned = text
    for pattern in PII_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def anonymize_profile_for_llm(profile: HouseholdProfile) -> str:
    """Convert household profile to a non-identifying summary for the Gemini prompt."""
    traits: list[str] = []
    if profile.has_children:
        traits.append("young child")
    if profile.has_elderly:
        traits.append("elderly member")
    if profile.has_respiratory_condition:
        traits.append("respiratory sensitivity")
    group = ", ".join(traits) if traits else "general adult household"
    purifier = "has HEPA purifier" if profile.has_purifier else "no purifier"
    return (
        f"Anonymized household in {profile.region_code}: {group}; "
        f"{purifier}; cooking={profile.cooking_fuel.value}; commute={profile.commute_mode.value}."
    )


def extract_numbers(text: str) -> set[float]:
    matches = re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", text)
    return {round(float(m), 2) for m in matches}


def validate_grounded_numbers(
    reply_text: str,
    allowed_numbers: set[float],
    ignore_constants: set[float] | None = None,
) -> list[float]:
    """Return any numbers in an LLM reply that did NOT come from tool outputs."""
    # Common safe constants (mask names like N95, PM2.5, PM10, GRAP 1-4, emergency 112/108, 24h)
    safe_defaults = {
        1.0, 2.0, 3.0, 4.0, 2.5, 10.0, 15.0, 24.0, 95.0, 108.0, 112.0,
    }
    if ignore_constants:
        safe_defaults |= ignore_constants

    allowed_rounded = {round(n, 2) for n in allowed_numbers} | safe_defaults
    found = extract_numbers(reply_text)
    ungrounded = sorted(n for n in found if n not in allowed_rounded)
    return ungrounded
