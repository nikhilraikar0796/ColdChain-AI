
from app.db.tools import (
    get_telemetry_overview,
    get_tier2_escalation_candidates,
    get_temperature_review_candidates,
)


def test_tool(name, tool, expected_fields):
    print(f"\n========== {name} ==========")

    result = tool.invoke({"limit": 3})

    if not isinstance(result, list):
        raise AssertionError("Tool must return a list.")

    if len(result) > 3:
        raise AssertionError("Tool exceeded the requested limit.")

    if result:
        missing_fields = set(expected_fields) - set(result[0].keys())

        if missing_fields:
            raise AssertionError(
                f"Missing fields: {missing_fields}"
            )

        print(f"Records returned: {len(result)}")
        print(f"Fields returned: {len(result[0])}")
        print("Sample record:")

        for key, value in result[0].items():
            print(f"  {key}: {value}")

    else:
        print("No records returned.")

    print(f"{name}: PASS")


def main():
    test_tool(
        "TELEMETRY OVERVIEW",
        get_telemetry_overview,
        [
            "telemetry_id",
            "recorded_at",
            "iot_temperature",
            "risk_classification",
            "delay_probability",
        ],
    )

    test_tool(
        "TIER 2 ESCALATION CANDIDATES",
        get_tier2_escalation_candidates,
        [
            "telemetry_id",
            "risk_classification",
            "delay_probability",
            "tier2_escalation_condition_met",
            "escalation_status_note",
        ],
    )

    test_tool(
        "TEMPERATURE REVIEW CANDIDATES",
        get_temperature_review_candidates,
        [
            "telemetry_id",
            "iot_temperature",
            "temperature_above_4c",
            "applicability_note",
        ],
    )

    print("\n========== FINAL RESULT ==========")
    print("ALL THREE SQL TOOL TESTS: PASS")


if __name__ == "__main__":
    main()
