"""Curated WHO, CPCB, ICMR, and CAQM knowledge chunks for grounded retrieval."""

from __future__ import annotations

CURATED_GUIDELINES: list[dict[str, str]] = [
    {
        "id": "who-2021-pm25",
        "source": "WHO Air Quality Guidelines (2021)",
        "audience": "general",
        "text": "The WHO 24-hour guideline for PM2.5 is 15 ug/m3 and the annual guideline is 5 ug/m3. Fine particulate matter penetrates deep into the lungs and bloodstream.",
    },
    {
        "id": "cpcb-aqi-scale",
        "source": "CPCB National Air Quality Index",
        "audience": "general",
        "text": "India CPCB AQI bands: Good (0-50), Satisfactory (51-100), Moderate (101-200), Poor (201-300), Very Poor (301-400), and Severe (401-500+).",
    },
    {
        "id": "icmr-masks-children",
        "source": "ICMR / MoHFW Winter Air Pollution Advisory",
        "audience": "families",
        "text": "Well-fitted N95 or FFP2 masks significantly cut PM2.5 inhalation outdoors during Poor to Severe air days. Cloth masks do not filter fine PM2.5 particles effectively. Keep children and elderly indoors during morning inversion peaks.",
    },
    {
        "id": "caqm-grap-delhi",
        "source": "CAQM GRAP Schedule (Delhi NCR)",
        "audience": "delhi_ncr",
        "text": "Delhi NCR GRAP triggers: Stage I (AQI 201-300), Stage II (301-400), Stage III (401-450, BS-III petrol/BS-IV diesel curbs & primary school hybrid advisories), Stage IV (>450, severe emergency curbs).",
    },
    {
        "id": "who-indoor-lowcost",
        "source": "WHO / Peer-Reviewed Indoor Air Guidance",
        "audience": "low_cost",
        "text": "Low-cost indoor exposure reduction: close windows during peak smog hours, seal door gaps with damp towels, wet-mop instead of dry sweeping, avoid burning incense/dhoop, run kitchen exhaust during cooking. Avoid ozone-producing ionizers; houseplants have negligible impact on PM2.5.",
    },
]
