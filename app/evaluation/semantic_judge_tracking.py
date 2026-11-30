
"""MLflow tracking for optional semantic response-quality evaluations."""

from typing import Any

import mlflow

from app.evaluation.semantic_judge import (
    SEMANTIC_JUDGE_VERSION,
    evaluate_semantic_dataset,
)
from app.mlops.tracking import (
    configure_mlflow,
    log_json_artifact,
    log_text_artifact,
)


EXPERIMENT_NAME = "coldchain-semantic-quality"


def _build_run_metadata(report: dict[str, Any]) -> dict[str, Any]:
    """Build non-sensitive, reproducible semantic evaluation metadata."""

    benchmark = report["benchmark"]
    summary = report["summary"]

    return {
        "dataset_name": benchmark["dataset_name"],
        "dataset_version": benchmark["dataset_version"],
        "evaluator": benchmark["evaluator"],
        "evaluator_version": SEMANTIC_JUDGE_VERSION,
        "evaluation_mode": benchmark["evaluation_mode"],
        "judge_model": benchmark["judge_model"],
        "score_range": benchmark["score_range"],
        "total_cases": summary["total_cases"],
    }


def _build_text_report(report: dict[str, Any]) -> str:
    """Create a human-readable semantic evaluation report."""

    benchmark = report["benchmark"]
    summary = report["summary"]

    dimensions = (
        "relevance",
        "completeness",
        "groundedness",
        "consistency",
        "clarity",
    )

    lines = [
        "# ColdChain-AI Semantic Response Quality Evaluation",
        "",
        f"- Dataset: {benchmark['dataset_name']}",
        f"- Dataset version: {benchmark['dataset_version']}",
        f"- Judge model: {benchmark['judge_model']}",
        f"- Evaluator version: {benchmark['evaluator_version']}",
        f"- Evaluation mode: {benchmark['evaluation_mode']}",
        f"- Score range: {benchmark['score_range']}",
        "",
        "## Semantic evaluation summary",
        "",
        f"- Total cases: {summary['total_cases']}",
        f"- Overall mean score: {summary['mean_score']}",
        "",
        "## Dimension scores",
        "",
    ]

    for dimension in dimensions:
        lines.append(
            f"- {dimension.title()}: "
            f"{summary[f'mean_{dimension}']}"
        )

    lines.extend([
        "",
        "## Case-level results",
        "",
        "| Case | Mean | Relevance | Completeness | Groundedness | "
        "Consistency | Clarity |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])

    for result in report["results"]:
        scores = result["scores"]

        lines.append(
            f"| {result['case_id']} "
            f"| {result['mean_score']} "
            f"| {scores['relevance']} "
            f"| {scores['completeness']} "
            f"| {scores['groundedness']} "
            f"| {scores['consistency']} "
            f"| {scores['clarity']} |"
        )

    lines.extend([
        "",
        "## Limitations and interpretation",
        "",
    ])

    for limitation in report["limitations"]:
        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "Semantic scores are model-generated assessments, not ground truth. "
        "They must be interpreted alongside the independent deterministic "
        "response-grounding benchmark. A semantic score cannot override "
        "a deterministic guardrail failure.",
        "",
    ])

    return "\n".join(lines)


def log_semantic_judge_run(report: dict[str, Any]) -> str:
    """Record an already completed semantic evaluation in local MLflow.

    This function never initiates a Groq request.
    """

    required_top_level = {
        "benchmark",
        "summary",
        "results",
        "limitations",
    }

    if not isinstance(report, dict) or not required_top_level.issubset(report):
        raise ValueError("Invalid semantic evaluation report.")

    benchmark = report["benchmark"]
    summary = report["summary"]

    required_summary = {
        "total_cases",
        "mean_score",
        "mean_relevance",
        "mean_completeness",
        "mean_groundedness",
        "mean_consistency",
        "mean_clarity",
    }

    if not isinstance(summary, dict) or not required_summary.issubset(summary):
        raise ValueError("Invalid semantic evaluation summary.")

    if not isinstance(report["results"], list) or not report["results"]:
        raise ValueError("Semantic evaluation results must be non-empty.")

    if not isinstance(report["limitations"], list):
        raise ValueError("Semantic evaluation limitations must be a list.")

    required_benchmark = {
        "dataset_name",
        "dataset_version",
        "evaluator",
        "evaluator_version",
        "evaluation_mode",
        "judge_model",
        "score_range",
    }

    if not required_benchmark.issubset(benchmark):
        raise ValueError("Semantic evaluation benchmark metadata is incomplete.")

    for key in (
        "mean_score",
        "mean_relevance",
        "mean_completeness",
        "mean_groundedness",
        "mean_consistency",
        "mean_clarity",
    ):
        value = summary[key]

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 1.0 <= value <= 5.0
        ):
            raise ValueError(f"Invalid semantic metric: {key}")

    metadata = _build_run_metadata(report)

    experiment_id = configure_mlflow(EXPERIMENT_NAME)

    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name="groq-semantic-quality",
    ) as run:
        mlflow.set_tags(metadata)

        metrics = {
            "mean_score": summary["mean_score"],
            "mean_relevance": summary["mean_relevance"],
            "mean_completeness": summary["mean_completeness"],
            "mean_groundedness": summary["mean_groundedness"],
            "mean_consistency": summary["mean_consistency"],
            "mean_clarity": summary["mean_clarity"],
            "total_cases": summary["total_cases"],
        }

        mlflow.log_metrics(metrics)

        log_json_artifact(
            report,
            "evaluation/semantic_judge_results.json",
        )

        log_text_artifact(
            _build_text_report(report),
            "evaluation/semantic_judge_report.md",
        )

        return run.info.run_id


def run_and_track_semantic_judge() -> str:
    """Run the live Groq semantic judge and record its results.

    This is an explicit live-evaluation operation and incurs Groq API usage.
    It is not called by normal application startup or pytest.
    """

    report = evaluate_semantic_dataset()
    return log_semantic_judge_run(report)
