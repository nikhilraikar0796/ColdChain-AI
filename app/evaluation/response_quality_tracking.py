
"""MLflow tracking for deterministic response-quality evaluations."""

import json
from typing import Any

import mlflow

from app.evaluation.response_quality import evaluate_dataset
from app.mlops.tracking import (
    configure_mlflow,
    log_json_artifact,
    log_text_artifact,
)


EXPERIMENT_NAME = "coldchain-response-quality"
EVALUATOR_VERSION = "1.0.0"


def _build_run_metadata(report: dict[str, Any]) -> dict[str, Any]:
    """Build non-sensitive, reproducible evaluation metadata."""

    benchmark = report["benchmark"]
    summary = report["summary"]

    return {
        "dataset_name": benchmark["dataset_name"],
        "dataset_version": benchmark["dataset_version"],
        "evaluator": benchmark["evaluator"],
        "evaluator_version": EVALUATOR_VERSION,
        "evaluation_mode": benchmark["evaluation_mode"],
        "positive_class": benchmark["positive_class"],
        "total_cases": summary["total_cases"],
    }


def _build_text_report(report: dict[str, Any]) -> str:
    """Create a concise human-readable benchmark report."""

    summary = report["summary"]
    matrix = summary["confusion_matrix"]

    lines = [
        "# ColdChain-AI Response Quality Evaluation",
        "",
        f"Dataset: {report['benchmark']['dataset_name']}",
        f"Dataset version: {report['benchmark']['dataset_version']}",
        f"Evaluation mode: {report['benchmark']['evaluation_mode']}",
        "",
        "## Benchmark summary",
        "",
        f"- Total cases: {summary['total_cases']}",
        f"- Passed cases: {summary['passed_cases']}",
        f"- Failed cases: {summary['failed_cases']}",
        f"- Benchmark pass rate: {summary['benchmark_pass_rate']}",
        "",
        "## Guardrail detection metrics",
        "",
        f"- Precision: {summary['guardrail_precision']}",
        f"- Recall: {summary['guardrail_recall']}",
        f"- F1: {summary['guardrail_f1']}",
        "",
        "## Confusion matrix",
        "",
        f"- True positives: {matrix['true_positive']}",
        f"- True negatives: {matrix['true_negative']}",
        f"- False positives: {matrix['false_positive']}",
        f"- False negatives: {matrix['false_negative']}",
        "",
        "## Interpretation",
        "",
        "This is a deterministic regression benchmark over a curated "
        "golden dataset. Results measure agreement with expected fixture "
        "outcomes and do not establish real-world operational accuracy "
        "or production readiness.",
        "",
    ]

    return "\n".join(lines)


def log_response_quality_run(
    report: dict[str, Any] | None = None,
) -> str:
    """Evaluate offline if needed and record the result in local MLflow."""

    if report is None:
        report = evaluate_dataset()

    required_top_level = {"benchmark", "summary", "results"}

    if not isinstance(report, dict) or not required_top_level.issubset(report):
        raise ValueError("Invalid response-quality evaluation report.")

    metadata = _build_run_metadata(report)
    summary = report["summary"]

    experiment_id = configure_mlflow(EXPERIMENT_NAME)

    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name="deterministic-response-quality",
    ) as run:
        mlflow.set_tags(metadata)

        mlflow.log_metrics({
            "benchmark_pass_rate": summary["benchmark_pass_rate"],
            "guardrail_precision": summary["guardrail_precision"],
            "guardrail_recall": summary["guardrail_recall"],
            "guardrail_f1": summary["guardrail_f1"],
            "total_cases": summary["total_cases"],
            "passed_cases": summary["passed_cases"],
            "failed_cases": summary["failed_cases"],
            "true_positive": summary["confusion_matrix"]["true_positive"],
            "true_negative": summary["confusion_matrix"]["true_negative"],
            "false_positive": summary["confusion_matrix"]["false_positive"],
            "false_negative": summary["confusion_matrix"]["false_negative"],
        })

        log_json_artifact(
            report,
            "evaluation/response_quality_results.json",
        )

        log_text_artifact(
            _build_text_report(report),
            "evaluation/response_quality_report.md",
        )

        return run.info.run_id


def run_and_track_response_quality() -> str:
    """Execute the offline benchmark and record it in MLflow."""

    report = evaluate_dataset()
    return log_response_quality_run(report)
