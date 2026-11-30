# MLflow Experiment Tracking

## Overview

ColdChain-AI uses MLflow 3.18.0 to record experiment parameters, metrics, metadata, and selected evaluation artifacts.

The current configuration is local-only. It does not require an MLflow cloud account or a remote tracking server.

MLflow is used to maintain experiment history and make evaluation results reproducible and auditable. It does not imply that the application has production MLOps infrastructure.

## Local tracking architecture

The shared configuration is implemented in `app/mlops/tracking.py`.

| Component | Location | Purpose |
|---|---|---|
| Tracking metadata | `mlflow.db` | Local SQLite database for experiments and runs |
| Artifact storage | `mlartifacts/` | Local files logged by experiment runs |
| Shared tracking utility | `app/mlops/tracking.py` | Tracking URI, experiment setup, and artifact-path validation |

Both `mlflow.db` and `mlartifacts/` are excluded from version control through `.gitignore`.

Existing experiment history is retained when experiment scripts are run again. The shared configuration selects existing experiments rather than recreating them.

## Tracked experiments

### 1. Predictive feasibility

**Experiment:** `coldchain-predictive-feasibility`

**Run:** `predictive-feasibility-comparison`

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

**Experiment:** `coldchain-rule-engine-regression`

**Run:** `golden-rule-regression`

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

### 3. Semantic response-quality evaluation

**Experiment:** `coldchain-semantic-quality`

**Implementation:**

- `app/evaluation/semantic_judge.py`
- `app/evaluation/semantic_judge_tracking.py`
- `scripts/run_semantic_judge.py`

This experiment tracks independent semantic evaluation of generated responses using a Groq-hosted `openai/gpt-oss-120b` model.

The model is accessed through the Groq provider. No OpenAI API is used.

The evaluator uses structured Pydantic output and scores five dimensions on a 1–5 scale:

1. Relevance.
2. Completeness.
3. Groundedness.
4. Consistency.
5. Clarity.

The evaluation uses the nine-case golden response dataset:

`evals/golden_responses.json`

Version: `1.1.0`

The judge receives the user query, reference criteria, available SQL/SOP/rule evidence, and candidate response. Expected validation verdicts and expected issue categories are excluded from the judge input.

The semantic judge is a diagnostic evaluator. It does not replace or override the deterministic production response validator.

#### Latest live evaluation

Latest run ID:

`8822145aac864726959948747ba6ecaf`

| Metric | Result |
|---|---:|
| Total cases | 9 |
| Mean overall score | 3.6222 / 5 |
| Mean relevance | 4.2222 / 5 |
| Mean completeness | 3.1111 / 5 |
| Mean groundedness | 3.2222 / 5 |
| Mean consistency | 3.1111 / 5 |
| Mean clarity | 4.4444 / 5 |

An earlier live run was also recorded:

`f7e4ff6dc342430bb7e84471049cbeaf`

Its overall mean score was 3.4667 / 5.

The two runs produced different scores on the same frozen benchmark. This demonstrates that semantic judge outputs can vary even when the model temperature is configured to zero.

The difference must not be interpreted as an application improvement or regression without a corresponding code or dataset change and further controlled evaluation.

#### Logged metrics and metadata

The semantic tracking workflow records:

- Overall mean score.
- Mean score for each of the five dimensions.
- Total number of evaluated cases.
- Dataset metadata and version.
- Evaluator name and version.
- Evaluation mode.
- Judge model identifier.

#### Logged artifacts

- `evaluation/semantic_judge_results.json`
- `evaluation/semantic_judge_report.md`

The JSON artifact contains case-level evaluation results. The Markdown artifact provides a readable evaluation report.

#### Evaluation limitations

- The benchmark contains only nine golden response cases.
- Scores are generated by an LLM judge, not independently established ground truth.
- Live judge outputs can vary between runs.
- Human-reviewed calibration and a larger benchmark are required.
- The results do not establish real-world response quality or production readiness.

### 4. Deterministic response-quality tracking

**Implementation:**

- `app/evaluation/response_quality.py`
- `app/evaluation/response_quality_tracking.py`

The deterministic response-quality evaluator uses the production `validate_final_answer()` function to evaluate candidate responses against the golden response dataset.

The benchmark contains nine cases, including expected-valid and expected-invalid responses.

The recorded fixture evaluation produced:

| Metric | Result |
|---|---:|
| Total cases | 9 |
| Expected valid | 4 |
| Expected invalid | 5 |
| True positives | 5 |
| True negatives | 4 |
| False positives | 0 |
| False negatives | 0 |
| Precision | 1.00 |
| Recall | 1.00 |
| F1 | 1.00 |

These values represent agreement with expected labels in the frozen benchmark. They do not demonstrate perfect validation on arbitrary production responses.

Response-quality tracking is implemented separately from semantic-judge tracking. The deterministic evaluator and semantic judge measure different aspects of response quality.

## Running the experiments

Run commands from the repository root with the project virtual environment activated.

### Predictive feasibility

```cmd
python scripts\audit_nonlinear_signal.py
```

### Rule-engine regression

```cmd
python evals\run_rule_evaluation.py
```

### Deterministic response-quality evaluation

```cmd
python -c "from app.evaluation.response_quality import evaluate_dataset; import json; print(json.dumps(evaluate_dataset(), indent=2))"
```

### Live semantic evaluation and MLflow tracking

```cmd
python scripts\run_semantic_judge.py
```

The semantic judge runner requires valid Groq configuration and makes live model calls. It should be run deliberately rather than as part of an offline unit-test suite.

The tracking function `log_semantic_judge_run(report)` can log an already-completed report without invoking Groq. The separate `run_and_track_semantic_judge()` workflow performs live evaluation before tracking.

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
- Groq credentials must not be stored in experiment artifacts or logs.

Do not commit local tracking databases or artifacts unless a separate, reviewed data-retention decision explicitly requires it.

## Automated tests

The MLflow and evaluation tracking implementations have dedicated tests:

- `tests/test_mlflow_tracking.py`
- `tests/test_response_quality_tracking.py`
- `tests/test_semantic_judge_tracking.py`

The semantic judge and deterministic response-quality implementations also have their own evaluation tests.

The latest verified complete regression suite reported:

**125 passed, 4 warnings.**

The warnings comprised three SWIG deprecation warnings and one LangChain MCP beta API warning.

Tests use injected reports and test doubles where appropriate, avoiding unnecessary live Groq calls during offline tracking tests.

## Current limitations

This is a local development tracking setup, not production MLOps infrastructure.

It does not currently provide:

- A remotely hosted tracking server.
- Centralized multi-user experiment access.
- Configured remote artifact storage.
- Production backup and disaster recovery.
- Model registry or automated model promotion.
- Production model serving or monitoring.
- Automated evaluation scheduling.
- Human-reviewed semantic-judge calibration.
- Production token-usage and cost monitoring.

These capabilities would require separate architecture, security, deployment, and operational decisions.
