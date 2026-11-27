
from app.rules.tools import evaluate_cold_chain_rules


def main():
    print("========== RULE TOOL SCENARIO TEST ==========")

    telemetry_id = 6

    result = evaluate_cold_chain_rules.invoke(
        {"telemetry_id": telemetry_id}
    )

    assert result["status"] == "success"

    print(f"\nTelemetry ID: {telemetry_id}")
    print("\nRule outcomes:")

    actual_statuses = {}

    for rule in result["rule_results"]:
        actual_statuses[rule["rule_id"]] = rule["status"]

        print(
            f'{rule["rule_id"]}: '
            f'{rule["status"].upper()}'
        )

        print(f'  Message: {rule["message"]}')
        print(f'  Limitations: {rule["limitations"]}')

    expected_statuses = {
        "CC-001": "triggered",
        "CC-002": "not_evaluable",
        "CC-003": "not_evaluable",
    }

    assert actual_statuses == expected_statuses, (
        f"Unexpected rule outcomes: {actual_statuses}"
    )

    summary = result["summary"]

    assert summary["triggered_count"] == 1
    assert summary["not_triggered_count"] == 0
    assert summary["not_evaluable_count"] == 2

    print("\nAll expected rule outcomes verified.")
    print("RULE TOOL SCENARIO TEST: PASS")


if __name__ == "__main__":
    main()
