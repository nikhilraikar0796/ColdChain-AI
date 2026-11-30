
"""Shared, validated local MLflow configuration for ColdChain-AI."""

import re
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

import mlflow


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRACKING_DATABASE = PROJECT_ROOT / "mlflow.db"
ARTIFACT_ROOT = PROJECT_ROOT / "mlartifacts"

TRACKING_URI = f"sqlite:///{TRACKING_DATABASE.as_posix()}"

EXPERIMENT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")


def _validate_experiment_name(experiment_name: str) -> str:
    """Validate experiment names before using them in filesystem paths."""

    if not isinstance(experiment_name, str):
        raise TypeError("experiment_name must be a string.")

    if not EXPERIMENT_NAME_PATTERN.fullmatch(experiment_name):
        raise ValueError(
            "Invalid experiment name. Use 1-128 characters containing "
            "letters, numbers, underscores, hyphens or periods. "
            "The name must start with a letter or number."
        )

    return experiment_name


def _validate_artifact_path(artifact_file: str) -> str:
    """Validate relative artifact paths to prevent path traversal."""

    if not isinstance(artifact_file, str) or not artifact_file.strip():
        raise ValueError("artifact_file must be a non-empty string.")

    if "\\" in artifact_file or "\x00" in artifact_file:
        raise ValueError("Artifact paths must use safe forward-slash separators.")

    decoded_path = unquote(artifact_file)
    if "\\" in decoded_path or "\x00" in decoded_path:
        raise ValueError("Artifact paths must use safe forward-slash separators.")
    path = PurePosixPath(decoded_path)

    if (
        path.is_absolute()
        or not path.parts
        or any(part in {"", ".", ".."} for part in path.parts)
        or ":" in path.parts[0]
    ):
        raise ValueError("Artifact path must be a safe relative path.")

    return artifact_file


def configure_mlflow(experiment_name: str) -> str:
    """Configure local SQLite tracking and select an experiment.

    Experiment metadata is stored in mlflow.db.
    Experiment artifacts remain under mlartifacts/.
    No dataset or trained model is uploaded to an external tracking service.
    """

    experiment_name = _validate_experiment_name(experiment_name)

    TRACKING_DATABASE.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)

    # Explicitly configure local tracking on every initialization.
    mlflow.set_tracking_uri(TRACKING_URI)

    experiment = mlflow.get_experiment_by_name(experiment_name)

    if experiment is None:
        experiment_artifact_root = (ARTIFACT_ROOT / experiment_name).resolve()

        if not experiment_artifact_root.is_relative_to(ARTIFACT_ROOT.resolve()):
            raise ValueError("Experiment artifact directory escapes artifact root.")

        experiment_artifact_root.mkdir(parents=True, exist_ok=True)

        experiment_id = mlflow.create_experiment(
            name=experiment_name,
            artifact_location=experiment_artifact_root.as_uri(),
        )
    else:
        experiment_id = experiment.experiment_id

        # Do not silently modify an existing experiment's artifact location.
        if experiment.lifecycle_stage != "active":
            raise ValueError(
                f"MLflow experiment '{experiment_name}' is not active."
            )

    mlflow.set_experiment(experiment_id=experiment_id)

    return experiment_id


def log_json_artifact(payload: dict, artifact_file: str) -> None:
    """Log a JSON-compatible dictionary to the active MLflow run."""

    if not isinstance(payload, dict):
        raise TypeError("payload must be a dictionary.")

    artifact_file = _validate_artifact_path(artifact_file)

    mlflow.log_dict(payload, artifact_file)


def log_text_artifact(content: str, artifact_file: str) -> None:
    """Log text content to the active MLflow run."""

    if not isinstance(content, str):
        raise TypeError("content must be a string.")

    artifact_file = _validate_artifact_path(artifact_file)

    mlflow.log_text(content, artifact_file)
