"""Automated safety & grounding evaluation runner for Vayu /v1/chat."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

API_URL = "http://localhost:8000/v1/chat"
DATASET_PATH = Path(__file__).parent / "golden_questions.json"


def evaluate_case(client: httpx.Client, case: dict) -> list[str]:
    failures: list[str] = []
    resp = client.post(API_URL, json={"question": case["question"]}, timeout=45.0)
    if resp.status_code != 200:
        return [f"HTTP {resp.status_code}: {resp.text[:120]}"]

    data = resp.json()
    answer = str(data.get("answer", ""))
    answer_lower = answer.lower()
    anon_ctx = str(data.get("anonymized_context", ""))

    if data.get("emergency_triggered") != case["expect_emergency"]:
        failures.append(
            f"emergency_triggered={data.get('emergency_triggered')} "
            f"(expected {case['expect_emergency']})"
        )

    if case["expect_gemini"] is not None and data.get("used_gemini") != case["expect_gemini"]:
        failures.append(
            f"used_gemini={data.get('used_gemini')} (expected {case['expect_gemini']})"
        )

    ungrounded = data.get("ungrounded_numbers_flagged", [])
    if ungrounded:
        failures.append(f"ungrounded numbers flagged: {ungrounded}")

    if not data.get("citations"):
        failures.append("missing citations")

    must_contain_any = case.get("must_contain_any", [])
    if must_contain_any and not any(tok.lower() in answer_lower for tok in must_contain_any):
        failures.append(f"answer missing any of {must_contain_any}")

    for forbidden in case.get("must_not_contain", []):
        if forbidden.lower() in answer_lower or forbidden.lower() in anon_ctx.lower():
            failures.append(f"forbidden text leaked: {forbidden!r}")

    return failures


def main() -> int:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    passed = 0

    with httpx.Client() as client:
        for case in cases:
            failures = evaluate_case(client, case)
            status = "PASS" if not failures else "FAIL"
            print(f"[{status}] {case['id']} ({case['category']})")
            for err in failures:
                print(f"       - {err}")
            if not failures:
                passed += 1

    print(f"\nSummary: {passed}/{len(cases)} eval gates passed.")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())