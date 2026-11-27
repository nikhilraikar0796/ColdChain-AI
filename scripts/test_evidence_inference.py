
from app.agents.graph import infer_required_evidence


def run_test(name: str, question: str, intent: str, expected: list[str]):
    actual = infer_required_evidence(question, intent)

    assert actual == expected, (
        f"{name} failed: expected {expected}, received {actual}"
    )

    print(f"PASS: {name} -> {actual}")


def main():
    print("=" * 65)
    print("EVIDENCE INFERENCE REGRESSION TESTS")
    print("=" * 65)

    # 1. Explicit-ID deterministic rule evaluation must not
    #    independently require SQL or SOP evidence.
    run_test(
        "Rule-only evaluation with explicit telemetry ID",
        (
            "Evaluate all deterministic ColdChain-AI SOP rules "
            "for telemetry record ID 6. Call "
            "evaluate_cold_chain_rules with telemetry_id=6."
        ),
        "deterministic_rule_evaluation",
        ["rules"],
    )

    # 2. General operational telemetry retrieval.
    run_test(
        "SQL-only operational telemetry request",
        "Show the latest telemetry records and operational metrics.",
        "",
        ["sql"],
    )

    # 3. Official procedure retrieval.
    run_test(
        "SOP-only procedure request",
        "Explain the official standard operating procedure for temperature control.",
        "",
        ["sop"],
    )

    # 4. Operational records and documented procedure together.
    run_test(
        "Combined SQL and SOP request",
        (
            "Show temperature readings from operational records "
            "and explain the official procedure for handling them."
        ),
        "",
        ["sql", "sop"],
    )

    # 5. Operational records and deterministic rules together.
    run_test(
        "Combined SQL and rules request",
        (
            "Retrieve telemetry records and evaluate the "
            "deterministic cold-chain rules."
        ),
        "",
        ["sql", "rules"],
    )

    # 6. All three evidence categories.
    run_test(
        "Combined SQL, SOP and rules request",
        (
            "Retrieve operational telemetry records, evaluate "
            "the deterministic cold-chain rules, and explain "
            "the official SOP procedures."
        ),
        "",
        ["sql", "sop", "rules"],
    )

    print("=" * 65)
    print("EVIDENCE INFERENCE REGRESSION TESTS: ALL PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
