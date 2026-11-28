
import copy
import json
from pathlib import Path

import pytest

from evals.run_rule_evaluation import (
    calculate_metrics,
    load_dataset,
    run_evaluation,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DATASET = PROJECT_ROOT / "evals" / "golden_rules.json"


def test_golden_dataset_contains_expected_cases():
    dataset = load_dataset(GOLDEN_DATASET)

    assert len(dataset["cases"]) == 30
    assert dataset["rules"] == ["CC-001", "CC-002", "CC-003"]


def test_all_golden_cases_pass():
    dataset = load_dataset(GOLDEN_DATASET)

    report = run_evaluation(dataset)

    assert report["summary"]["total_cases"] == 30
    assert report["summary"]["passed_cases"] == 30
    assert report["summary"]["failed_cases"] == 0
    assert report["summary"]["total_rule_evaluations"] == 90
    assert report["summary"]["overall_status_accuracy"] == 1.0


def test_each_rule_has_perfect_golden_case_accuracy():
    dataset = load_dataset(GOLDEN_DATASET)

    report = run_evaluation(dataset)

    for rule_id in dataset["rules"]:
        metrics = report["per_rule_metrics"][rule_id]

        assert metrics["accuracy"] == 1.0
        assert metrics["correct"] == 30
        assert metrics["total"] == 30


def test_metrics_calculate_confusion_and_triggered_scores():
    comparisons = [
        {"expected": "triggered", "actual": "triggered"},
        {"expected": "triggered", "actual": "not_evaluable"},
        {"expected": "not_triggered", "actual": "triggered"},
        {"expected": "not_triggered", "actual": "not_triggered"},
        {"expected": "not_evaluable", "actual": "not_evaluable"},
    ]

    metrics = calculate_metrics(comparisons)

    assert metrics["total"] == 5
    assert metrics["correct"] == 3
    assert metrics["incorrect"] == 2
    assert metrics["accuracy"] == pytest.approx(0.6)

    assert metrics["triggered_precision"] == pytest.approx(0.5)
    assert metrics["triggered_recall"] == pytest.approx(0.5)
    assert metrics["triggered_f1"] == pytest.approx(0.5)

    assert metrics["not_evaluable_accuracy"] == 1.0
    assert metrics["evaluable_case_accuracy"] == pytest.approx(0.5)


def test_loader_rejects_duplicate_case_ids(tmp_path):
    dataset = load_dataset(GOLDEN_DATASET)
    dataset["cases"][1]["case_id"] = dataset["cases"][0]["case_id"]

    path = tmp_path / "duplicate_cases.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate case ID"):
        load_dataset(path)


def test_loader_rejects_invalid_expected_status(tmp_path):
    dataset = load_dataset(GOLDEN_DATASET)
    dataset["cases"][0]["expected"]["CC-001"] = "unknown_status"

    path = tmp_path / "invalid_status.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="invalid expected status"):
        load_dataset(path)


def test_loader_rejects_mismatched_expected_rules(tmp_path):
    dataset = load_dataset(GOLDEN_DATASET)
    dataset["cases"][0]["expected"].pop("CC-003")

    path = tmp_path / "mismatched_rules.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")

    with pytest.raises(ValueError, match="exactly match"):
        load_dataset(path)


def test_evaluator_reports_intentionally_wrong_expectation():
    dataset = copy.deepcopy(load_dataset(GOLDEN_DATASET))

    original = dataset["cases"][0]["expected"]["CC-001"]
    dataset["cases"][0]["expected"]["CC-001"] = next(
        status
        for status in ("triggered", "not_triggered", "not_evaluable")
        if status != original
    )

    report = run_evaluation(dataset)

    assert report["summary"]["failed_cases"] == 1
    assert report["summary"]["passed_cases"] == 29
    assert report["summary"]["overall_status_accuracy"] < 1.0
    assert len(report["failures"]) == 1
