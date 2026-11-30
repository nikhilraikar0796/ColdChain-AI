import pytest
import mlflow

from app.mlops import tracking


@pytest.mark.parametrize("name", [
    "coldchain-test",
    "coldchain_validation_2026",
    "Experiment.01",
])
def test_valid_experiment_names_are_accepted(name):
    assert tracking._validate_experiment_name(name) == name


@pytest.mark.parametrize("name", [
    "../outside",
    "",
    ".",
    "name/with/slash",
    "name with spaces",
])
def test_invalid_experiment_names_are_rejected(name):
    with pytest.raises(ValueError):
        tracking._validate_experiment_name(name)


@pytest.mark.parametrize("artifact_path", [
    "metadata/safe.json",
    "reports/result.csv",
    "evaluation/report.json",
])
def test_valid_artifact_paths_are_accepted(artifact_path):
    assert tracking._validate_artifact_path(artifact_path) == artifact_path


@pytest.mark.parametrize("artifact_path", [
    "../outside.json",
    "metadata/../../outside.json",
    "/absolute/path.json",
    "metadata\\outside.json",
    "",
])
def test_unsafe_artifact_paths_are_rejected(artifact_path):
    with pytest.raises(ValueError):
        tracking._validate_artifact_path(artifact_path)


def test_configure_mlflow_reuses_existing_experiment(tmp_path, monkeypatch):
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

    experiment_name = "coldchain-isolated-test"

    try:
        first_id = tracking.configure_mlflow(experiment_name)
        second_id = tracking.configure_mlflow(experiment_name)

        assert first_id == second_id
        assert database.exists()
        assert (artifact_root / experiment_name).is_dir()

        experiment = mlflow.get_experiment(first_id)

        assert experiment is not None
        assert experiment.name == experiment_name

    finally:
        mlflow.set_tracking_uri(original_tracking_uri)
