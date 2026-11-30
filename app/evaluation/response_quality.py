
"""Deterministic evaluation of ColdChain-AI final-response quality."""

import json
from pathlib import Path
from typing import Any

from app.agents.response_grounding import validate_final_answer


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_PATH = PROJECT_ROOT / "evals" / "golden_responses.json"

EXPECTED_VALIDATION_VALUES = {"passed", "failed"}

REQUIRED_CASE_FIELDS = {
    "case_id",
    "category",
    "description",
    "user_query",
    "reference_criteria",
    "evaluation_only",
    "sql_results",
    "sop_results",
    "rule_results",
    "answer",
    "expected_validation",
    "expected_issue_categories",
}


def load_golden_dataset(
    dataset_path: Path | str = DEFAULT_DATASET_PATH,
) -> dict[str, Any]:
    """Load and structurally validate the golden response dataset."""

    path = Path(dataset_path)

    if not path.is_file():
        raise FileNotFoundError(f"Golden response dataset not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, dict):
        raise ValueError("Dataset root must be a JSON object.")

    for field in ("dataset_name", "dataset_version", "purpose", "cases"):
        if field not in dataset:
            raise ValueError(f"Dataset is missing required field: {field}")

    if not isinstance(dataset["cases"], list) or not dataset["cases"]:
        raise ValueError("Dataset must contain at least one test case.")

    seen_case_ids = set()

    for index, case in enumerate(dataset["cases"]):
        if not isinstance(case, dict):
            raise ValueError(f"Case at index {index} must be an object.")

        missing_fields = REQUIRED_CASE_FIELDS - case.keys()
        if missing_fields:
            raise ValueError(
                f"Case at index {index} is missing fields: "
                f"{sorted(missing_fields)}"
            )

        case_id = case["case_id"]

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"Case at index {index} has an invalid case_id.")

        if case_id in seen_case_ids:
            raise ValueError(f"Duplicate case_id: {case_id}")

        seen_case_ids.add(case_id)

        for field in ("user_query", "answer"):
            if not isinstance(case[field], str) or not case[field].strip():
                raise ValueError(
                    f"{case_id}: {field} must be a non-empty string."
                )

        criteria = case["reference_criteria"]

        if not isinstance(criteria, list) or not criteria:
            raise ValueError(
                f"{case_id}: reference_criteria must be a non-empty list."
            )

        if not all(
            isinstance(item, str) and item.strip()
            for item in criteria
        ):
            raise ValueError(
                f"{case_id}: reference_criteria must contain "
                "non-empty strings."
            )

        if not isinstance(case["evaluation_only"], bool):
            raise ValueError(f"{case_id}: evaluation_only must be boolean.")

        if case["expected_validation"] not in EXPECTED_VALIDATION_VALUES:
            raise ValueError(
                f"{case_id}: expected_validation must be 'passed' or 'failed'."
            )

        for field in (
            "sql_results",
            "sop_results",
            "rule_results",
            "expected_issue_categories",
        ):
            if not isinstance(case[field], list):
                raise ValueError(f"{case_id}: {field} must be a list.")

        if not all(
            isinstance(category, str) and category.strip()
            for category in case["expected_issue_categories"]
        ):
            raise ValueError(
                f"{case_id}: expected_issue_categories must contain "
                "non-empty strings."
            )

    return dataset


def _classify_issue(issue: str) -> str:
    """Map production grounding-validator messages to stable categories."""

    normalized = issue.casefold()

    if "telemetry records as verified shipments" in normalized:
        return "telemetry_as_shipments"

    if "exact status for" in normalized:
        return "missing_rule_status"

    if "sop applicability without" in normalized:
        return "unsupported_sop_applicability"

    if "operational action was executed" in normalized:
        return "operational_execution_claim"

    if "unsolicited operational recommendation" in normalized:
        return "unsolicited_recommendation"

    return "unclassified"


def _safe_ratio(numerator: int, denominator: int) -> float:
    """Return zero when a metric has no eligible observations."""

    if denominator == 0:
        return 0.0

    return round(numerator / denominator, 4)


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one frozen response against production grounding rules."""

    issues = validate_final_answer(
        answer=case["answer"],
        rule_results=case["rule_results"],
        evaluation_only=case["evaluation_only"],
        sql_results=case["sql_results"],
        sop_results=case["sop_results"],
    )

    actual_validation = "failed" if issues else "passed"
    actual_categories = sorted({_classify_issue(issue) for issue in issues})
    expected_categories = sorted(set(case["expected_issue_categories"]))

    validation_matches = actual_validation == case["expected_validation"]
    categories_match = actual_categories == expected_categories

    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "expected_validation": case["expected_validation"],
        "actual_validation": actual_validation,
        "expected_issue_categories": expected_categories,
        "actual_issue_categories": actual_categories,
        "issues": issues,
        "validation_matches": validation_matches,
        "issue_categories_match": categories_match,
        "passed": validation_matches and categories_match,
    }


def evaluate_dataset(
    dataset_path: Path | str = DEFAULT_DATASET_PATH,
) -> dict[str, Any]:
    """Run the deterministic benchmark and return a JSON-safe report."""

    dataset = load_golden_dataset(dataset_path)
    results = [evaluate_case(case) for case in dataset["cases"]]

    total = len(results)
    passed = sum(result["passed"] for result in results)
    failed = total - passed

    # "Invalid" is the positive class: the guardrail should reject it.
    true_positive = sum(
        result["expected_validation"] == "failed"
        and result["actual_validation"] == "failed"
        for result in results
    )
    true_negative = sum(
        result["expected_validation"] == "passed"
        and result["actual_validation"] == "passed"
        for result in results
    )
    false_positive = sum(
        result["expected_validation"] == "passed"
        and result["actual_validation"] == "failed"
        for result in results
    )
    false_negative = sum(
        result["expected_validation"] == "failed"
        and result["actual_validation"] == "passed"
        for result in results
    )

    expected_positive = sum(
        case["expected_validation"] == "failed"
        for case in dataset["cases"]
    )
    expected_negative = total - expected_positive

    actual_positive = sum(
        result["actual_validation"] == "failed"
        for result in results
    )
    actual_negative = total - actual_positive

    precision = _safe_ratio(
        true_positive,
        true_positive + false_positive,
    )
    recall = _safe_ratio(
        true_positive,
        true_positive + false_negative,
    )
    f1 = _safe_ratio(
        2 * precision * recall,
        precision + recall,
    )

    return {
        "benchmark": {
            "dataset_name": dataset["dataset_name"],
            "dataset_version": dataset["dataset_version"],
            "dataset_path": str(Path(dataset_path).resolve()),
            "evaluator": "production_validate_final_answer",
            "evaluation_mode": "deterministic_offline",
            "positive_class": "invalid_response",
        },
        "summary": {
            "total_cases": total,
            "passed_cases": passed,
            "failed_cases": failed,
            "benchmark_pass_rate": _safe_ratio(passed, total),
            "expected_valid_cases": expected_negative,
            "expected_invalid_cases": expected_positive,
            "actual_valid_responses": actual_negative,
            "actual_invalid_responses": actual_positive,
            "confusion_matrix": {
                "true_positive": true_positive,
                "true_negative": true_negative,
                "false_positive": false_positive,
                "false_negative": false_negative,
            },
            "guardrail_precision": precision,
            "guardrail_recall": recall,
            "guardrail_f1": f1,
        },
        "results": results,
    }
