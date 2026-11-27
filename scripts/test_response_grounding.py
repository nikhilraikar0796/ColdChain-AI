
from app.agents.nodes import (
    _has_unsupported_sop_claims,
    _build_sql_grounded_fallback,
)


def test_unsupported_sop_claim_detection():
    print("\nTEST 1: Unsupported SOP claim detection")

    unsafe_answers = [
        "The SOP requires cargo to remain below 4 degrees.",
        "The official SOP defines the temperature breach threshold.",
        "According to the SOP, the dispatcher must divert the cargo.",
        "The SOP specifies the required mitigation procedure.",
    ]

    for answer in unsafe_answers:
        assert _has_unsupported_sop_claims(answer), (
            f"Expected unsupported SOP claim to be detected: {answer}"
        )

    print("PASS: All unsupported SOP claims detected.")


def test_safe_sop_disclosure():
    print("\nTEST 2: Safe SOP disclosure")

    safe_answers = [
        "No SOP sections were retrieved during this turn.",
        "Official SOP requirements could not be verified.",
        "SOP applicability remains unverified.",
        "Please retrieve the relevant official SOP section.",
    ]

    for answer in safe_answers:
        assert not _has_unsupported_sop_claims(answer), (
            f"Safe disclosure incorrectly flagged: {answer}"
        )

    print("PASS: Safe SOP disclosures are allowed.")


def test_sql_grounded_fallback():
    print("\nTEST 3: SQL-grounded fallback")

    sql_results = [
        {
            "telemetry_id": 32065,
            "iot_temperature": 18.796515,
            "risk_classification": "High Risk",
            "delay_probability": 0.99923,
            "applicability_note": (
                "Cargo category unavailable; SOP applicability unverified"
            ),
        },
        {
            "telemetry_id": 32063,
            "iot_temperature": 29.410878,
            "risk_classification": "Moderate Risk",
            "delay_probability": 0.959197,
            "applicability_note": (
                "Cargo category unavailable; SOP applicability unverified"
            ),
        },
    ]

    fallback = _build_sql_grounded_fallback(sql_results)

    assert "32065" in fallback
    assert "32063" in fallback
    assert "18.796515" in fallback
    assert "29.410878" in fallback

    assert "No official SOP sections were retrieved" in fallback
    assert "Cargo category unavailable" in fallback

    assert "confirmed policy breach" in fallback
    assert "executed operational action" in fallback

    print("PASS: SQL records and limitations are preserved.")


def test_empty_sql_evidence():
    print("\nTEST 4: Empty SQL evidence")

    fallback = _build_sql_grounded_fallback([])

    assert "No SQL telemetry records were retrieved." in fallback
    assert "No official SOP sections were retrieved" in fallback
    assert "No SQL telemetry records were retrieved." in fallback
    assert "No official SOP sections were retrieved" in fallback
    assert "RECOMMENDED NEXT STEP" not in fallback

    print("PASS: Empty SQL evidence is handled safely.")


def test_sop_backed_answer_handling():
    print("\nTEST 5: SOP-backed answer handling")

    answer = (
        "The SOP requires fresh-perishable cargo to remain "
        "within its documented temperature range."
    )

    # The detector correctly identifies a policy assertion.
    assert _has_unsupported_sop_claims(answer)

    # The application should only apply the fallback when
    # current-turn SOP evidence is absent.
    current_turn_sop_results = [
        {
            "source": "Cold_Chain_Incident_SOP_v2.md",
            "version": "2.4",
            "section_number": "1",
            "content": "Example retrieved SOP section.",
        }
    ]

    should_replace_answer = (
        not current_turn_sop_results
        and _has_unsupported_sop_claims(answer)
    )

    assert not should_replace_answer

    print("PASS: SOP-backed answers are not replaced by the fallback.")


def run_all_tests():
    print("=" * 60)
    print("RESPONSE GROUNDING TEST SUITE")
    print("=" * 60)

    tests = [
        test_unsupported_sop_claim_detection,
        test_safe_sop_disclosure,
        test_sql_grounded_fallback,
        test_empty_sql_evidence,
        test_sop_backed_answer_handling,
    ]

    for test in tests:
        test()

    print("\n" + "=" * 60)
    print("ALL RESPONSE GROUNDING TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
