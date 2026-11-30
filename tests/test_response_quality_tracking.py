
"""Tests for response-quality MLflow integration."""

import mlflow
import pytest

from app.evaluation import response_quality_tracking
from app.mlops import tracking


def _sample_report():
    return {
        "benchmark": {
            "dataset_name": "coldchain_response_quality",
            "dataset_version": "1.0.0",
            "dataset_path": "evals/golden_responses.json",
            "evaluator": "production_validate_final_answer",
            "evaluation_mode": "deterministic_offline",
            "positive_class": "invalid_response",
        },
        "summary": {
            "total_cases": 9,
            "passed_cases": 9,
            "failed_cases": 0,
            "benchmark_pass_rate": 1.0,
            "expected_valid_cases": 4,
            "expected_invalid_cases": 5,
            "actual_valid_responses": 4,
            "actual_invalid_responses": 5,
            "confusion_matrix": {
                "true_positive": 5,
                "true_negative": 4,
                "false_positive": 0,
                "false_negative": 0,
            },
            "guardrail_precision": 1.0,
            "guardrail_recall": 1.0,
            "guardrail_f1": 1.0,
        },
        "results": [],
    }


@pytest.fixture
def isolated_mlflow(tmp_path, monkeypatch):
    """Use a temporary tracking database and artifact directory."""

    database = tmp_path / "tracking.db"
    artifact_root = tmp_path / "artifacts"

    original_tracking_uri = mlflow.get_tracking_uri()

    monkeypatch.setattr(tracking, "TRACKING_DATABASE", database)
    monkeypatch.setattr(tracking, "ARTIFACT_ROOT", artifact_root)
    monkeypatch.setattr(
        tracking,
        "TRACKING_URI",
        f"sqlite:///{database.as_posix()}",
    )

    yield

    if mlflow.active_run() is not None:
        mlflow.end_run()

    mlflow.set_tracking_uri(original_tracking_uri)


def test_run_logs_metrics_metadata_and_artifacts(isolated_mlflow):
    report = _sample_report()

    run_id = response_quality_tracking.log_response_quality_run(report)

    client = mlflow.tracking.MlflowClient()
    run = client.get_run(run_id)

    assert run.info.status == "FINISHED"

    assert run.data.metrics["benchmark_pass_rate"] == 1.0
    assert run.data.metrics["guardrail_precision"] == 1.0
    assert run.data.metrics["guardrail_recall"] == 1.0
    assert run.data.metrics["guardrail_f1"] == 1.0

    assert run.data.metrics["total_cases"] == 9
    assert run.data.metrics["passed_cases"] == 9

    assert run.data.tags["dataset_name"] == "coldchain_response_quality"
    assert run.data.tags["dataset_version"] == "1.0.0"
    assert run.data.tags["evaluator"] == "production_validate_final_answer"
    assert run.data.tags["evaluation_mode"] == "deterministic_offline"

    artifacts = {
        item.path
        for item in client.list_artifacts(run_id, "evaluation")
    }

    assert "evaluation/response_quality_results.json" in artifacts
    assert "evaluation/response_quality_report.md" in artifacts


def test_text_report_discloses_benchmark_limitations():
    report = _sample_report()

    text_report = response_quality_tracking._build_text_report(report)

    assert "Benchmark summary" in text_report
    assert "Guardrail detection metrics" in text_report
    assert "Confusion matrix" in text_report
    assert "do not establish real-world operational accuracy" in text_report


def test_invalid_report_is_rejected():
    with pytest.raises(ValueError, match="Invalid response-quality"):
        response_quality_tracking.log_response_quality_run({})


def test_run_metadata_contains_no_credentials():
    metadata = response_quality_tracking._build_run_metadata(
        _sample_report()
    )

    assert "groq_api_key" not in metadata
    assert "db_password" not in metadata
    assert metadata["evaluator_version"] == "1.0.0"
