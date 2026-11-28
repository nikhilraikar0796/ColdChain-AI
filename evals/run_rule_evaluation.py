
"""Run the deterministic ColdChain-AI golden rule benchmark."""

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.rules.engine import ColdChainRuleEngine
from app.rules.models import RuleStatus


VALID_STATUSES = {status.value for status in RuleStatus}


def load_dataset(path: Path) -> dict[str, Any]:
    """Load and validate the golden dataset structure."""

    with path.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, dict):
        raise ValueError("Dataset root must be a JSON object.")

    rules = dataset.get("rules")
    cases = dataset.get("cases")

    if not isinstance(rules, list) or not rules:
        raise ValueError("Dataset must contain a non-empty rules list.")

    if not isinstance(cases, list) or not cases:
        raise ValueError("Dataset must contain a non-empty cases list.")

    if len(set(rules)) != len(rules):
        raise ValueError("Duplicate rule IDs found in dataset.")

    case_ids = set()

    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("Every case must be an object.")

        case_id = case.get("case_id")
        record = case.get("record")
        expected = case.get("expected")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("Every case must have a case_id.")

        if case_id in case_ids:
            raise ValueError(f"Duplicate case ID: {case_id}")

        case_ids.add(case_id)

        if not isinstance(record, dict):
            raise ValueError(f"{case_id}: record must be an object.")

        if not isinstance(expected, dict):
            raise ValueError(f"{case_id}: expected must be an object.")

        if set(expected) != set(rules):
            raise ValueError(
                f"{case_id}: expected rule IDs must exactly match dataset rules."
            )

        for rule_id, status in expected.items():
            if status not in VALID_STATUSES:
                raise ValueError(
                    f"{case_id}: invalid expected status for {rule_id}: {status}"
                )

    return dataset


def calculate_metrics(
    comparisons: list[dict[str, str]],
) -> dict[str, Any]:
    """Calculate multiclass metrics and one-vs-rest triggered metrics."""

    statuses = sorted(VALID_STATUSES)

    total = len(comparisons)
    correct = sum(
        item["expected"] == item["actual"]
        for item in comparisons
    )

    confusion = {
        expected: {
            actual: 0
            for actual in statuses
        }
        for expected in statuses
    }

    for item in comparisons:
        confusion[item["expected"]][item["actual"]] += 1

    triggered_tp = confusion["triggered"]["triggered"]

    triggered_fp = sum(
        confusion[expected]["triggered"]
        for expected in statuses
        if expected != "triggered"
    )

    triggered_fn = sum(
        confusion["triggered"][actual]
        for actual in statuses
        if actual != "triggered"
    )

    precision_denominator = triggered_tp + triggered_fp
    recall_denominator = triggered_tp + triggered_fn

    precision = (
        triggered_tp / precision_denominator
        if precision_denominator
        else 0.0
    )

    recall = (
        triggered_tp / recall_denominator
        if recall_denominator
        else 0.0
    )

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    evaluable_items = [
        item for item in comparisons
        if item["expected"] != "not_evaluable"
    ]

    evaluable_correct = sum(
        item["expected"] == item["actual"]
        for item in evaluable_items
    )

    return {
        "total": total,
        "correct": correct,
        "incorrect": total - correct,
        "accuracy": correct / total if total else 0.0,
        "confusion_matrix": confusion,
        "triggered_precision": precision,
        "triggered_recall": recall,
        "triggered_f1": f1,
        "not_evaluable_accuracy": (
            confusion["not_evaluable"]["not_evaluable"]
            / sum(confusion["not_evaluable"].values())
            if sum(confusion["not_evaluable"].values())
            else None
        ),
        "evaluable_case_accuracy": (
            evaluable_correct / len(evaluable_items)
            if evaluable_items
            else None
        ),
    }


def run_evaluation(dataset: dict[str, Any]) -> dict[str, Any]:
    """Evaluate every golden case against the production rule engine."""

    engine = ColdChainRuleEngine()

    rule_comparisons = {
        rule_id: []
        for rule_id in dataset["rules"]
    }

    case_results = []
    failures = []

    for case in dataset["cases"]:
        record = case["record"]
        expected = case["expected"]

        actual_results = engine.evaluate_all(record)

        actual_by_rule = {
            result.rule_id: result.status.value
            for result in actual_results
        }

        case_comparisons = {}
        case_passed = True

        for rule_id in dataset["rules"]:
            expected_status = expected[rule_id]
            actual_status = actual_by_rule.get(rule_id, "missing")

            comparison = {
                "expected": expected_status,
                "actual": actual_status,
            }

            rule_comparisons[rule_id].append(comparison)
            case_comparisons[rule_id] = comparison

            if expected_status != actual_status:
                case_passed = False

        case_result = {
            "case_id": case["case_id"],
            "description": case["description"],
            "record_id": record.get("telemetry_id"),
            "passed": case_passed,
            "results": case_comparisons,
        }

        case_results.append(case_result)

        if not case_passed:
            failures.append(case_result)

    per_rule_metrics = {
        rule_id: calculate_metrics(comparisons)
        for rule_id, comparisons in rule_comparisons.items()
    }

    all_comparisons = [
        comparison
        for comparisons in rule_comparisons.values()
        for comparison in comparisons
    ]

    overall_metrics = calculate_metrics(all_comparisons)

    passed_cases = sum(
        result["passed"]
        for result in case_results
    )

    return {
        "report_type": "deterministic_rule_regression",
        "dataset_name": dataset["dataset_name"],
        "dataset_version": dataset["dataset_version"],
        "purpose": dataset["purpose"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_cases": len(case_results),
            "passed_cases": passed_cases,
            "failed_cases": len(failures),
            "case_pass_rate": (
                passed_cases / len(case_results)
                if case_results else 0.0
            ),
            "total_rule_evaluations": overall_metrics["total"],
            "correct_rule_evaluations": overall_metrics["correct"],
            "incorrect_rule_evaluations": overall_metrics["incorrect"],
            "overall_status_accuracy": overall_metrics["accuracy"],
        },
        "overall_metrics": overall_metrics,
        "per_rule_metrics": per_rule_metrics,
        "failures": failures,
        "case_results": case_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ColdChain-AI deterministic rule evaluation."
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).with_name("golden_rules.json"),
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("rule_evaluation_report.json"),
    )

    args = parser.parse_args()

    try:
        dataset = load_dataset(args.dataset)
        report = run_evaluation(dataset)

        args.output.parent.mkdir(parents=True, exist_ok=True)

        with args.output.open("w", encoding="utf-8") as file:
            json.dump(report, file, indent=2, ensure_ascii=False)

        summary = report["summary"]

        print("\nCOLDCHAIN-AI RULE EVALUATION")
        print("=" * 42)
        print(f"Dataset version: {report['dataset_version']}")
        print(f"Total cases: {summary['total_cases']}")
        print(f"Passed cases: {summary['passed_cases']}")
        print(f"Failed cases: {summary['failed_cases']}")
        print(
            "Case pass rate: "
            f"{summary['case_pass_rate']:.2%}"
        )
        print(
            "Rule status accuracy: "
            f"{summary['overall_status_accuracy']:.2%}"
        )

        print("\nPER-RULE ACCURACY")
        for rule_id, metrics in report["per_rule_metrics"].items():
            print(
                f"{rule_id}: "
                f"{metrics['accuracy']:.2%} "
                f"({metrics['correct']}/{metrics['total']})"
            )

        print(f"\nReport saved to: {args.output}")

        if report["failures"]:
            print("\nFAILED CASES")
            for failure in report["failures"]:
                print(f"- {failure['case_id']}: {failure['description']}")

            return 1

        print("\nAll golden cases passed.")
        return 0

    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
