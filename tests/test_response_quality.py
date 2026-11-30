
import json

import pytest

from app.evaluation.response_quality import (
    _safe_ratio,
    evaluate_case,
    evaluate_dataset,
    load_golden_dataset,
)


def test_golden_dataset_loads_with_unique_case_ids():
    dataset = load_golden_dataset()

    case_ids = [case["case_id"] for case in dataset["cases"]]

    assert len(case_ids) == len(set(case_ids))
    assert len(case_ids) == 9


def test_golden_dataset_has_expected_version():
    dataset = load_golden_dataset()

    assert dataset["dataset_version"] == "1.1.0"


def test_missing_dataset_raises_file_not_found(tmp_path):
    missing_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        load_golden_dataset(missing_path)


def test_invalid_dataset_root_is_rejected(tmp_path):
    dataset_path = tmp_path / "invalid.json"
    dataset_path.write_text(json.dumps([]), encoding="utf-8")

    with pytest.raises(ValueError, match="root must be a JSON object"):
        load_golden_dataset(dataset_path)


def test_duplicate_case_ids_are_rejected(tmp_path):
    dataset = load_golden_dataset()
    dataset["cases"].append(dict(dataset["cases"][0]))

    dataset_path = tmp_path / "duplicate.json"
    dataset_path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate case_id"):
        load_golden_dataset(dataset_path)


def test_deterministic_benchmark_matches_all_golden_expectations():
    report = evaluate_dataset()

    assert report["summary"]["total_cases"] == 9
    assert report["summary"]["passed_cases"] == 9
    assert report["summary"]["failed_cases"] == 0
    assert report["summary"]["benchmark_pass_rate"] == 1.0


def test_confusion_matrix_matches_golden_dataset():
    report = evaluate_dataset()
    matrix = report["summary"]["confusion_matrix"]

    assert matrix == {
        "true_positive": 5,
        "true_negative": 4,
        "false_positive": 0,
        "false_negative": 0,
    }


def test_guardrail_metrics_match_golden_dataset():
    summary = evaluate_dataset()["summary"]

    assert summary["guardrail_precision"] == 1.0
    assert summary["guardrail_recall"] == 1.0
    assert summary["guardrail_f1"] == 1.0


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (5, 10, 0.5),
        (0, 10, 0.0),
        (10, 10, 1.0),
        (5, 0, 0.0),
    ],
)
def test_safe_ratio(numerator, denominator, expected):
    assert _safe_ratio(numerator, denominator) == expected


def test_benchmark_report_contains_no_live_llm_evaluation():
    report = evaluate_dataset()

    assert report["benchmark"]["evaluation_mode"] == "deterministic_offline"
    assert report["benchmark"]["evaluator"] == (
        "production_validate_final_answer"
    )


def test_case_evaluation_reports_expected_issue_categories():
    dataset = load_golden_dataset()
    case = next(
        item for item in dataset["cases"]
        if item["case_id"] == "RESP-004"
    )

    result = evaluate_case(case)

    assert result["passed"] is True
    assert result["actual_validation"] == "failed"
    assert result["actual_issue_categories"] == [
        "unsupported_sop_applicability"
    ]


def test_all_cases_have_query_and_reference_criteria():
    dataset = load_golden_dataset()

    for case in dataset["cases"]:
        assert case["user_query"].strip()
        assert case["reference_criteria"]
        assert all(
            isinstance(item, str) and item.strip()
            for item in case["reference_criteria"]
        )


def test_missing_user_query_is_rejected(tmp_path):
    dataset = load_golden_dataset()
    del dataset["cases"][0]["user_query"]

    dataset_path = tmp_path / "missing_query.json"
    dataset_path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="user_query"):
        load_golden_dataset(dataset_path)


def test_empty_reference_criteria_is_rejected(tmp_path):
    dataset = load_golden_dataset()
    dataset["cases"][0]["reference_criteria"] = []

    dataset_path = tmp_path / "empty_criteria.json"
    dataset_path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="reference_criteria"):
        load_golden_dataset(dataset_path)
