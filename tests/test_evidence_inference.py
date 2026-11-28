import pytest

from app.agents.graph import infer_required_evidence


def test_sop_only_request_excludes_explicitly_rejected_rule_evaluation():
    question = (
        "Search the Cold Chain Incident SOP for the documented fresh-perishable "
        "temperature breach procedure and the port congestion diversion procedure. "
        "Return the document name, version, section numbers, applicable conditions, "
        "thresholds, and prescribed actions. Use the SOP search tool; do not query "
        "SQL telemetry or evaluate rules."
    )

    assert infer_required_evidence(question) == ["sop"]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        (
            "Retrieve the official SOP procedures for temperature control.",
            ["sop"],
        ),
        (
            "Evaluate cold-chain rules for telemetry_id 6.",
            ["rules"],
        ),
        (
            "Show the recent telemetry records and temperature readings.",
            ["sql"],
        ),
        (
            "Retrieve the SOP and evaluate the deterministic cold-chain rules.",
            ["sop", "rules"],
        ),
        (
            "Retrieve telemetry records, search the SOP, and evaluate cold-chain rules.",
            ["sql", "sop", "rules"],
        ),
    ],
)
def test_required_evidence_for_positive_requests(question, expected):
    assert infer_required_evidence(question) == expected