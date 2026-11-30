
import pytest

from app.agents.response_grounding import _has_sop_applicability_claim


@pytest.mark.parametrize(
    "answer",
    [
        "The SOP applies to this telemetry record.",
        "The retrieved SOP Section 1 applies to this telemetry record.",
        "SOP Section 2 applies to this shipment.",
        "This record is governed by the SOP.",
        "The telemetry record is subject to the SOP.",
        "This record qualifies for the SOP.",
    ],
)
def test_sop_applicability_claims_are_detected(answer):
    assert _has_sop_applicability_claim(answer) is True


@pytest.mark.parametrize(
    "answer",
    [
        "SOP Section 1 was retrieved for reference.",
        "The record has a temperature of 5.5 degrees Celsius.",
        "SOP applicability remains unverified.",
    ],
)
def test_sop_references_without_applicability_claims_are_not_flagged(answer):
    assert _has_sop_applicability_claim(answer) is False
