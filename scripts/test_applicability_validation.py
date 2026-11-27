
from app.agents.response_grounding import validate_final_answer


def check(name, answer, sql=None, sop=None, expected_issue=None):
    issues = validate_final_answer(
        answer=answer,
        rule_results=[],
        sql_results=sql or [],
        sop_results=sop or [],
    )

    passed = (
        any(expected_issue in issue for issue in issues)
        if expected_issue
        else not issues
    )

    print(
        f"{'PASS' if passed else 'FAIL'}: {name}"
    )

    if not passed:
        print(f"  Actual issues: {issues}")

    return passed


def main():
    print("=" * 65)
    print("SOP APPLICABILITY AND ACTION-EXECUTION TESTS")
    print("=" * 65)

    temperature_sop = [{
        "section_number": "1",
        "section_title": "Temperature Control",
        "content": (
            "Section 1: Fresh perishables temperature control. "
            "Temperature must remain between 0 and 4 degrees C."
        ),
    }]

    port_sop = [{
        "section_number": "2",
        "section_title": "Route Congestion",
        "content": (
            "Section 2: Port congestion and diversion procedures. "
            "Divert eligible loads to the Inland Empire depot."
        ),
    }]

    results = []

    # 1. Describing a retrieved procedure is allowed.
    results.append(check(
        "General SOP procedure description is allowed",
        "Section 1 describes temperature control for fresh perishables.",
        sop=temperature_sop,
    ))

    # 2. Claiming record applicability without cargo evidence is rejected.
    results.append(check(
        "Unsupported temperature SOP applicability is rejected",
        "The SOP applies to this telemetry record.",
        sop=temperature_sop,
        expected_issue="cargo_category",
    ))

    # 3. Applicability is allowed when cargo category is present.
    results.append(check(
        "Temperature applicability with cargo evidence is allowed",
        "The SOP applies to this telemetry record.",
        sql=[{"cargo_category": "Fresh Perishables"}],
        sop=temperature_sop,
    ))

    # 4. Port applicability without port evidence is rejected.
    results.append(check(
        "Unsupported port SOP applicability is rejected",
        "The SOP applies to this telemetry record.",
        sop=port_sop,
        expected_issue="port_name",
    ))

    # 5. Port applicability with port evidence is allowed.
    results.append(check(
        "Port applicability with port evidence is allowed",
        "The SOP applies to this telemetry record.",
        sql=[{"port_name": "Port of Long Beach"}],
        sop=port_sop,
    ))

    # 6. Positive action execution claim is rejected.
    results.append(check(
        "Completed diversion claim is rejected",
        "The shipment was successfully diverted.",
        expected_issue="action was executed",
    ))

    # 7. Explicitly negative execution statement must be allowed.
    results.append(check(
        "Negative action execution statement is allowed",
        "No operational action was executed.",
    ))

    # 8. A recommendation is not proof of execution.
    results.append(check(
        "Rule recommendation is not treated as execution",
        "The rule recommends diverting the load.",
    ))

    # 9. Rule-defined actions can be described as procedures.
    results.append(check(
        "Documented action procedure is allowed",
        "The SOP describes a procedure to restart auxiliary cooling.",
        sop=[{
            "content": (
                "If temperature exceeds 4 degrees C, "
                "the dispatcher restarts auxiliary cooling."
            )
        }],
    ))

    print("=" * 65)
    print(f"RESULT: {sum(results)}/{len(results)} tests passed")
    print("=" * 65)

    if not all(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
