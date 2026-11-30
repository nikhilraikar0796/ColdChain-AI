# MLflow Experiment Tracking

## Overview

ColdChain-AI uses MLflow 3.18.0 to record experiment parameters, metrics, metadata, and selected evaluation artifacts.

The current configuration is local-only. It does not require an MLflow cloud account or a remote tracking server.

## Local tracking architecture

The shared configuration is implemented in `app/mlops/tracking.py`.

| Component | Location | Purpose |
|---|---|---|
| Tracking metadata | `mlflow.db` | Local SQLite database for experiments and runs |
| Artifact storage | `mlartifacts/` | Local files logged by experiment runs |
| Shared tracking utility | `app/mlops/tracking.py` | Tracking URI, experiment setup, and artifact-path validation |

Both `mlflow.db` and `mlartifacts/` are excluded from version control through `.gitignore`.

Existing experiment history is retained when the experiment scripts are run again. The shared configuration selects existing experiments rather than recreating them.

## Tracked experiments

### 1. Predictive feasibility

Experiment: `coldchain-predictive-feasibility`

Run: `predictive-feasibility-comparison`

This experiment compares a mean baseline, linear regression, and ExtraTrees regression using a chronological train/test split.

| Model | MAE | RMSE | R2 |
|---|---:|---:|---:|
| Mean baseline | 3.695906 | 4.163646 | -0.000073 |
| Linear regression | 3.698446 | 4.167392 | -0.001873 |
| ExtraTrees regression | 3.713070 | 4.181086 | -0.008468 |

The run records model parameters, dataset hash, split metadata, metrics, and selected reports.

Logged artifacts include:

- `reports/nonlinear_model_signal_audit.txt`
- `reports/model_comparison.csv`
- `reports/feature_importance.csv`
- `metadata/experiment_metadata.json`
- `metadata/features.json`

The tested models did not outperform the mean baseline. This experiment supports the decision not to deploy a production shipment-delay prediction model.

### 2. Deterministic rule-engine regression

Experiment: `coldchain-rule-engine-regression`

Run: `golden-rule-regression`

The benchmark contains 30 golden cases and evaluates three deterministic rules per case.

| Metric | Result |
|---|---:|
| Golden cases | 30 |
| Rule-status evaluations | 90 |
| Cases passed | 30 |
| Cases failed | 0 |
| Expected-status agreement | 100% |

The run records benchmark parameters, aggregate and per-rule metrics, dataset information, and reports.

Logged artifacts include:

- `reports/rule_evaluation_report.json`
- `metadata/benchmark_metadata.json`

The 100% result measures agreement with expected statuses in the golden regression fixture. It is not real-world incident prediction accuracy or independent validation of operational outcomes.

## Running the experiments

Run commands from the repository root with the project virtual environment activated.

Predictive feasibility:

```cmd
python scripts/audit_nonlinear_signal.py
```

Rule-engine regression:

```cmd
python evals/run_rule_evaluation.py
```

The benchmark's pass/fail result is independent of MLflow tracking. A tracking failure is handled separately and must not be interpreted as a successful benchmark.

## Opening the MLflow UI

Start the local UI:

```cmd
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

Open:

`http://127.0.0.1:5000`

Run this command from the repository root so the relative SQLite URI resolves to the project's `mlflow.db`.

Stop the UI with `Ctrl+C`.

## Data handling and security boundaries

- The raw logistics dataset is not logged as an MLflow artifact.
- Trained model files are not logged as artifacts by these experiment workflows.
- Selected reports, metrics, parameters, and metadata are stored locally.
- The tracking database and artifact directory are ignored by Git.
- The configured UI binds to `127.0.0.1`, not all network interfaces.

Do not commit local tracking databases or artifacts unless a separate, reviewed data-retention decision explicitly requires it.

## Current limitations

This is a local development tracking setup, not production MLOps infrastructure.

It does not currently provide:

- A remotely hosted tracking server.
- Centralized multi-user experiment access.
- Configured remote artifact storage.
- Production backup and disaster recovery.
- Model registry or automated model promotion.
- Production model serving or monitoring.

These capabilities would require separate architecture, security, deployment, and operational decisions.
