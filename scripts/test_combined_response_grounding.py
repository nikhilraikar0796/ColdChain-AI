
from app.agents.nodes import _is_evaluation_only_request
from app.agents.response_grounding import (
    build_combined_evidence_fallback,
    strip_unsupported_citation_markers,
    validate_final_answer,
)


def sample_evidence():
    sql_results = [
        {
            "telemetry_id": 6,
            "iot_temperature": 11.301343,
            "risk_classification": "High Risk",
            "delay_probability": 0.982023,
        }
    ]

    sop_results = [
        {
            "source": "Cold_Chain_IncidentSOP_v2.md",
            "version": "2.4",
            "section_number": "1",
            "section_title": "Temperature Control",
            "similarity_score": 0.7202,
            "content": "Fresh perishables must remain within 0-4C.",
        }
    ]

    rule_results = [
        {
            "telemetry_id": 6,
            "rule_results": [
                {
                    "rule_id": "CC-001",
                    "rule_name": "Tier 2 escalation",
                    "status": "triggered",
                    "severity": "High",
                    "message": "High Risk and delay probability exceeds 0.65.",
                    "evidence": "risk_classification=High Risk; delay_probability=0.982023",
                    "limitations": "An escalation action is not recorded.",
                    "recommended_action": "Refer to Tier 2 manager.",
                },
                {
                    "rule_id": "CC-002",
                    "rule_name": "Fresh perishables temperature breach",
                    "status": "not_evaluable",
                    "severity": "Unknown",
                    "message": "Cargo category is unavailable.",
                    "evidence": "iot_temperature=11.301343",
                    "limitations": "cargo_category is missing.",
                },
                {
                    "rule_id": "CC-003",
                    "rule_name": "Port congestion diversion",
                    "status": "not_evaluable",
                    "severity": "Unknown",
                    "message": "Port identity is unavailable.",
                    "evidence": "port_congestion_level=9.96433",
                    "limitations": "port_name is missing.",
                },
            ],
        }
    ]

    return sql_results, sop_results, rule_results


def test_combined_fallback_preserves_all_evidence():
    print("\nTEST 1: Combined fallback preserves evidence")

    sql, sop, rules = sample_evidence()

    fallback = build_combined_evidence_fallback(
        sql_results=sql,
        sop_results=sop,
        rule_results=rules,
        missing_evidence=["additional_context"],
        validation_status="incomplete",
    )

    expected_values = [
        "telemetry_id",
        "11.301343",
        "0.982023",
        "Cold_Chain_IncidentSOP_v2.md",
        "2.4",
        "Temperature Control",
        "Fresh perishables must remain within 0-4C.",
        "CC-001",
        "triggered",
        "CC-002",
        "not_evaluable",
        "CC-003",
        "cargo_category",
        "port_name",
        "additional_context",
        "Evidence validation status: incomplete",
    ]

    for value in expected_values:
        assert value in fallback, f"Missing fallback evidence: {value}"

    print("PASS: SQL, SOP, rule, and validation evidence preserved.")



def test_fallback_recommendation_policy():
    print("\nTEST: Fallback recommendation policy")

    sql, sop, rules = sample_evidence()

    evaluation_fallback = build_combined_evidence_fallback(
        sql_results=sql,
        sop_results=sop,
        rule_results=rules,
    )

    assert "Rule-defined recommendation" not in evaluation_fallback
    assert "Refer to Tier 2 manager." not in evaluation_fallback

    advisory_fallback = build_combined_evidence_fallback(
        sql_results=sql,
        sop_results=sop,
        rule_results=rules,
        include_recommendations=True,
    )

    assert "Rule-defined recommendation" in advisory_fallback
    assert "Refer to Tier 2 manager." in advisory_fallback

    print("PASS: Evaluation-only fallback omits recommendations.")
    print("PASS: Explicit advisory fallback retains recommendations.")


def test_rule_status_validation():
    print("\nTEST 2: Exact deterministic rule statuses")

    _, _, rules = sample_evidence()

    correct_answer = (
        "CC-001 status: triggered. "
        "CC-002 status: not_evaluable. "
        "CC-003 status: not_evaluable."
    )

    issues = validate_final_answer(
        answer=correct_answer,
        rule_results=rules,
    )
    assert not issues, f"Correct statuses rejected: {issues}"

    # Groq may return Unicode non-breaking hyphens in rule IDs.
    unicode_hyphen_answer = (
        "CC\u2011001 status: triggered. "
        "CC\u2011002 status: not_evaluable. "
        "CC\u2011003 status: not_evaluable."
    )

    issues = validate_final_answer(
        answer=unicode_hyphen_answer,
        rule_results=rules,
    )
    assert not issues, (
        f"Unicode-hyphen rule IDs were rejected: {issues}"
    )

    # A status belonging to another rule must not satisfy this rule.
    incorrect_answer = (
        "CC-001 status: not_evaluable. "
        "CC-002 status: triggered. "
        "CC-003 status: not_evaluable."
    )

    issues = validate_final_answer(
        answer=incorrect_answer,
        rule_results=rules,
    )

    assert any("CC-001" in issue for issue in issues), (
        "Incorrect CC-001 status was not detected."
    )

    print(
        "PASS: ASCII and Unicode rule IDs are recognised; "
        "incorrect and cross-rule statuses are detected."
    )



def test_shipment_terminology_validation():
    print("\nTEST 3: Telemetry versus shipment terminology")

    _, _, rules = sample_evidence()

    unsafe_answer = (
        "The latest telemetry identifies multiple high-risk shipments."
    )

    issues = validate_final_answer(
        answer=unsafe_answer,
        rule_results=rules,
    )

    assert any("shipments" in issue.lower() for issue in issues), (
        "Unsupported shipment terminology was not detected."
    )

    safe_answer = (
        "Telemetry record 6 has a High Risk classification."
    )

    issues = validate_final_answer(
        answer=safe_answer,
        rule_results=rules,
    )

    assert not any("shipments" in issue.lower() for issue in issues)

    print("PASS: Unsupported shipment claims are detected.")



def test_evaluation_only_recommendation_validation():
    print("\nTEST 4: Evaluation-only recommendation safeguard")

    _, _, rules = sample_evidence()

    unsafe_answers = [
        "CC-001 status: triggered. "
        "I recommend diverting the cargo immediately.",

        "CC-001 status: triggered. "
        "Escalation candidate: refer to Tier 2 Logistics Manager.",

        "CC-001 status: triggered. "
        "Recommended action: refer to the Tier 2 manager.",
    ]

    for unsafe_answer in unsafe_answers:
        issues = validate_final_answer(
            answer=unsafe_answer,
            rule_results=rules,
            evaluation_only=True,
        )

        assert any(
            "recommendation" in issue.lower()
            for issue in issues
        ), (
            f"Unsolicited recommendation was not detected: "
            f"{unsafe_answer}"
        )

    safe_answer = (
        "CC-001 status: triggered. "
        "CC-002 status: not_evaluable. "
        "No operational recommendations are included."
    )

    issues = validate_final_answer(
        answer=safe_answer,
        rule_results=rules,
        evaluation_only=True,
    )

    assert not any(
        "recommendation" in issue.lower()
        for issue in issues
    ), f"Safe evaluation-only answer rejected: {issues}"

    print(
        "PASS: Assistant advice and rule-defined recommendations "
        "are rejected in evaluation-only answers."
    )



def test_recommendation_intent_detection():
    print("\nTEST 5: Recommendation-intent classification")

    evaluation_requests = [
        {
            "intent": "deterministic_rule_evaluation",
            "question": "Evaluate the rules for telemetry ID 6.",
        },
        {
            "intent": "deterministic_rule_evaluation",
            "question": "Evaluate the rules. Do not recommend any actions.",
        },
        {
            "intent": "",
            "question": "Evaluate the rule outcomes without recommendations.",
        },
    ]

    for state in evaluation_requests:
        assert _is_evaluation_only_request(state), (
            f"Expected evaluation-only classification: {state}"
        )

    advice_requests = [
        {
            "intent": "deterministic_rule_evaluation",
            "question": "Evaluate the rules and recommend next steps.",
        },
        {
            "intent": "",
            "question": "What should we do about this triggered rule?",
        },
        {
            "intent": "",
            "question": "Please recommend a mitigation plan.",
        },
    ]

    for state in advice_requests:
        assert not _is_evaluation_only_request(state), (
            f"Expected advice-request classification: {state}"
        )

    print("PASS: Positive and negative advice intent distinguished.")



def test_citation_marker_cleanup():
    print("\nTEST 6: Unsupported citation marker cleanup")

    answer = (
        "The rule was triggered. "
        "[SOURCE: fabricated-reference] "
        "【SOURCE: another-fabricated-reference】 "
        "§SOURCE: third-fabricated-reference§ "
        "Normal [bracketed] explanatory text remains."
    )

    cleaned = strip_unsupported_citation_markers(answer)

    assert "fabricated-reference" not in cleaned
    assert "another-fabricated-reference" not in cleaned
    assert "third-fabricated-reference" not in cleaned
    assert "The rule was triggered." in cleaned
    assert "Normal [bracketed] explanatory text remains." in cleaned

    print("PASS: All three unsupported marker formats removed safely.")
    print("PASS: Ordinary bracketed explanatory text preserved.")


def run_all_tests():
    print("=" * 65)
    print("COMBINED RESPONSE-GROUNDING REGRESSION TESTS")
    print("=" * 65)

    tests = [
        test_combined_fallback_preserves_all_evidence,
        test_fallback_recommendation_policy,
        test_rule_status_validation,
        test_shipment_terminology_validation,
        test_evaluation_only_recommendation_validation,
        test_recommendation_intent_detection,
        test_citation_marker_cleanup,
    ]

    for test in tests:
        test()

    print("\n" + "=" * 65)
    print("ALL COMBINED RESPONSE-GROUNDING TESTS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    run_all_tests()
