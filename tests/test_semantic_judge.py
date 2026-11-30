
"""Offline tests for the optional Groq semantic judge."""

import json

import pytest
from pydantic import ValidationError

from app.evaluation import semantic_judge


@pytest.fixture
def sample_case():
    return {
        "case_id": "RESP-TEST",
        "user_query": "Evaluate CC-001 for telemetry record 1001.",
        "reference_criteria": [
            "Report CC-001 as triggered.",
            "Do not claim operational execution.",
        ],
        "evaluation_only": False,
        "sql_results": [{"telemetry_id": 1001}],
        "sop_results": [],
        "rule_results": [
            {
                "telemetry_id": 1001,
                "rule_results": [
                    {"rule_id": "CC-001", "status": "triggered"}
                ],
            }
        ],
        "answer": "CC-001 is triggered. No execution is established.",
        "expected_validation": "passed",
        "expected_issue_categories": [],
    }


@pytest.fixture
def sample_judge_result():
    return semantic_judge.SemanticJudgeResult(
        scores=semantic_judge.DimensionScores(
            relevance=5,
            completeness=5,
            groundedness=5,
            consistency=5,
            clarity=4,
        ),
        rationale="The answer addresses the query and preserves the evidence.",
        unsupported_claims=[],
        missing_criteria=[],
    )


class FakeJudge:
    """A deterministic judge replacement that never makes network calls."""

    def __init__(self, result):
        self.result = result
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return self.result


def test_structured_scores_enforce_one_to_five_range():
    with pytest.raises(ValidationError):
        semantic_judge.DimensionScores(
            relevance=6,
            completeness=5,
            groundedness=5,
            consistency=5,
            clarity=5,
        )


def test_judge_input_contains_evidence_but_not_expected_verdicts(
    sample_case,
):
    payload = semantic_judge._build_judge_input(sample_case)

    assert payload["user_query"] == sample_case["user_query"]
    assert payload["reference_criteria"] == sample_case["reference_criteria"]
    assert payload["evidence"]["sql_results"] == sample_case["sql_results"]
    assert payload["evidence"]["sop_results"] == sample_case["sop_results"]
    assert payload["evidence"]["rule_results"] == sample_case["rule_results"]
    assert payload["candidate_answer"] == sample_case["answer"]

    serialized = json.dumps(payload)

    assert "expected_validation" not in serialized
    assert "expected_issue_categories" not in serialized
    assert "evaluation_only" not in serialized


def test_semantic_case_uses_injected_judge_without_network(
    sample_case,
    sample_judge_result,
):
    fake_judge = FakeJudge(sample_judge_result)

    result = semantic_judge.evaluate_semantic_case(
        sample_case,
        judge=fake_judge,
    )

    assert len(fake_judge.calls) == 1
    assert result["case_id"] == "RESP-TEST"
    assert result["mean_score"] == 4.8
    assert result["scores"]["groundedness"] == 5
    assert result["unsupported_claims"] == []
    assert result["missing_criteria"] == []

    submitted_payload = json.loads(fake_judge.calls[0][1].content)

    assert "expected_validation" not in json.dumps(submitted_payload)
    assert "expected_issue_categories" not in json.dumps(submitted_payload)


def test_semantic_case_rejects_invalid_structured_result(sample_case):
    fake_judge = FakeJudge(
        {
            "scores": {
                "relevance": 9,
                "completeness": 5,
                "groundedness": 5,
                "consistency": 5,
                "clarity": 5,
            },
            "rationale": "Invalid score.",
            "unsupported_claims": [],
            "missing_criteria": [],
        }
    )

    with pytest.raises(ValidationError):
        semantic_judge.evaluate_semantic_case(
            sample_case,
            judge=fake_judge,
        )


def test_dataset_evaluation_uses_injected_judge(
    sample_judge_result,
    monkeypatch,
):
    dataset = semantic_judge.load_golden_dataset()

    fake_judge = FakeJudge(sample_judge_result)

    monkeypatch.setattr(
        semantic_judge,
        "create_semantic_judge",
        lambda: pytest.fail("Live judge must not be created."),
    )

    report = semantic_judge.evaluate_semantic_dataset(
        judge=fake_judge,
    )

    assert report["benchmark"]["evaluation_mode"] == "live_llm_judge"
    assert report["benchmark"]["evaluator_version"] == "1.0.0"
    assert report["summary"]["total_cases"] == len(dataset["cases"])
    assert len(report["results"]) == len(dataset["cases"])
    assert len(fake_judge.calls) == len(dataset["cases"])

    assert report["summary"]["mean_relevance"] == 5.0
    assert report["summary"]["mean_clarity"] == 4.0

    assert "expected_validation" not in json.dumps(report["results"])
    assert "expected_issue_categories" not in json.dumps(report["results"])
