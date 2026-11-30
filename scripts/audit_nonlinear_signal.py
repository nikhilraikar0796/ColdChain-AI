
"""Diagnostic predictive feasibility audit with local MLflow tracking.

The original modelling methodology and calculations are preserved.
No raw dataset or trained model is uploaded or logged.
"""

import hashlib
import json
import platform
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import mlflow
import numpy as np
import pandas as pd
import sklearn

from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.mlops.tracking import configure_mlflow


# --------------------------------------------------
# 1. Paths and experiment configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "cleaned_supply_chain_data.csv"
REPORT_PATH = PROJECT_ROOT / "data" / "processed" / "nonlinear_model_signal_audit.txt"

EXPERIMENT_NAME = "coldchain-predictive-feasibility"
RUN_NAME = "predictive-feasibility-comparison"

TARGET = "delivery_time_deviation"

FEATURES = [
    "vehicle_gps_latitude",
    "vehicle_gps_longitude",
    "fuel_consumption_rate",
    "traffic_congestion_level",
    "warehouse_inventory_level",
    "loading_unloading_time",
    "handling_equipment_availability",
    "weather_condition_severity",
    "port_congestion_level",
    "shipping_costs",
    "supplier_reliability_score",
    "lead_time_days",
    "historical_demand",
    "iot_temperature",
    "route_risk_level",
    "customs_clearance_time",
    "driver_behavior_score",
    "fatigue_monitoring_score",
]

TRAIN_RATIO = 0.80
RANDOM_STATE = 42

EXTRA_TREES_PARAMS = {
    "n_estimators": 300,
    "min_samples_leaf": 5,
    "max_features": 1.0,
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}


# --------------------------------------------------
# 2. Load and validate data
# --------------------------------------------------

def load_data():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")

    df = pd.read_csv(DATA_PATH)

    required_columns = ["timestamp", TARGET] + FEATURES
    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Required columns missing from dataset: {missing_columns}"
        )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        errors="coerce"
    )

    if df["timestamp"].isna().any():
        raise ValueError(
            "Invalid timestamps found. Resolve them before modelling."
        )

    df = df.sort_values("timestamp").reset_index(drop=True)

    for column in FEATURES + [TARGET]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=[TARGET]).reset_index(drop=True)

    if len(df) < 10:
        raise ValueError("Insufficient records for the experiment.")

    return df


# --------------------------------------------------
# 3. Chronological train-test split
# --------------------------------------------------

def split_data(df):
    split_index = int(len(df) * TRAIN_RATIO)

    train_df = df.iloc[:split_index].copy()
    test_df = df.iloc[split_index:].copy()

    X_train = train_df[FEATURES]
    X_test = test_df[FEATURES]

    y_train = train_df[TARGET]
    y_test = test_df[TARGET]

    return X_train, X_test, y_train, y_test, train_df, test_df


# --------------------------------------------------
# 4. Evaluation and fingerprint helpers
# --------------------------------------------------

def evaluate_model(name, y_true, predictions):
    mae = mean_absolute_error(y_true, predictions)
    rmse = np.sqrt(mean_squared_error(y_true, predictions))
    r2 = r2_score(y_true, predictions)

    return {
        "model": name,
        "mae": mae,
        "rmse": rmse,
        "r2": r2,
    }


def calculate_dataset_sha256(path):
    """Calculate a dataset fingerprint without logging its contents."""

    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


# --------------------------------------------------
# 5. MLflow logging
# --------------------------------------------------

def log_experiment(
    df,
    train_df,
    test_df,
    results_df,
    importance_df,
    mae_improvement,
    rmse_improvement,
    dataset_sha256,
):
    """Log experiment metadata, metrics and reports to local MLflow."""

    configure_mlflow(EXPERIMENT_NAME)

    baseline_result = results_df.iloc[0]
    linear_result = results_df.iloc[1]
    extra_trees_result = results_df.iloc[2]

    metrics = {}

    for prefix, result in [
        ("mean_baseline", baseline_result),
        ("linear_regression", linear_result),
        ("extra_trees_regression", extra_trees_result),
    ]:
        metrics[f"{prefix}_mae"] = float(result["mae"])
        metrics[f"{prefix}_rmse"] = float(result["rmse"])
        metrics[f"{prefix}_r2"] = float(result["r2"])

    metrics["extra_trees_mae_improvement_pct"] = float(mae_improvement)
    metrics["extra_trees_rmse_improvement_pct"] = float(rmse_improvement)

    params = {
        "target": TARGET,
        "dataset_name": DATA_PATH.name,
        "dataset_sha256": dataset_sha256,
        "train_ratio": TRAIN_RATIO,
        "test_ratio": 1.0 - TRAIN_RATIO,
        "random_state": RANDOM_STATE,
        "total_rows": len(df),
        "training_rows": len(train_df),
        "testing_rows": len(test_df),
        "feature_count": len(FEATURES),
        "extra_trees_n_estimators": EXTRA_TREES_PARAMS["n_estimators"],
        "extra_trees_min_samples_leaf": EXTRA_TREES_PARAMS["min_samples_leaf"],
        "extra_trees_max_features": EXTRA_TREES_PARAMS["max_features"],
        "python_version": platform.python_version(),
        "mlflow_version": mlflow.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scikit_learn_version": sklearn.__version__,
        "training_period_start": str(train_df["timestamp"].min()),
        "training_period_end": str(train_df["timestamp"].max()),
        "testing_period_start": str(test_df["timestamp"].min()),
        "testing_period_end": str(test_df["timestamp"].max()),
    }

    metadata = {
        "experiment_name": EXPERIMENT_NAME,
        "run_name": RUN_NAME,
        "purpose": "Diagnostic predictive feasibility audit",
        "dataset": {
            "filename": DATA_PATH.name,
            "sha256": dataset_sha256,
            "total_rows": len(df),
        },
        "target": TARGET,
        "features": FEATURES,
        "split": {
            "method": "chronological",
            "train_ratio": TRAIN_RATIO,
            "test_ratio": 1.0 - TRAIN_RATIO,
            "training_rows": len(train_df),
            "testing_rows": len(test_df),
            "training_period": [
                str(train_df["timestamp"].min()),
                str(train_df["timestamp"].max()),
            ],
            "testing_period": [
                str(test_df["timestamp"].min()),
                str(test_df["timestamp"].max()),
            ],
        },
        "models": {
            "mean_baseline": "Mean of training target",
            "linear_regression": "Median imputation followed by LinearRegression",
            "extra_trees_regression": {
                "estimator": "ExtraTreesRegressor",
                "parameters": EXTRA_TREES_PARAMS,
            },
        },
        "metrics": metrics,
        "caveats": [
            "This is a diagnostic experiment, not a production model.",
            "No hyperparameter tuning was performed.",
            "Feature importance does not establish causation.",
            "Dataset provenance and target-generation methodology remain unverified.",
            "The raw dataset and trained models are not logged as artifacts.",
        ],
    }

    with mlflow.start_run(run_name=RUN_NAME) as run:
        mlflow.set_tags({
            "project": "ColdChain-AI",
            "experiment_type": "predictive_feasibility",
            "purpose": "diagnostic_only",
            "production_model": "false",
        })

        mlflow.log_params(params)
        mlflow.log_metrics(metrics)

        # Temporary files are used for supporting artifacts.
        # They are removed locally after MLflow has logged them.
        with tempfile.TemporaryDirectory() as temp_directory:
            temp_path = Path(temp_directory)

            comparison_path = temp_path / "model_comparison.csv"
            importance_path = temp_path / "feature_importance.csv"
            features_path = temp_path / "features.json"
            metadata_path = temp_path / "experiment_metadata.json"

            results_df.to_csv(comparison_path, index=False)
            importance_df.to_csv(importance_path, index=False)

            features_path.write_text(
                json.dumps(FEATURES, indent=2),
                encoding="utf-8",
            )

            metadata_path.write_text(
                json.dumps(metadata, indent=2, default=str),
                encoding="utf-8",
            )

            mlflow.log_artifact(
                str(REPORT_PATH),
                artifact_path="reports",
            )
            mlflow.log_artifact(
                str(comparison_path),
                artifact_path="reports",
            )
            mlflow.log_artifact(
                str(importance_path),
                artifact_path="reports",
            )
            mlflow.log_artifact(
                str(features_path),
                artifact_path="metadata",
            )
            mlflow.log_artifact(
                str(metadata_path),
                artifact_path="metadata",
            )

        print("\n========== MLFLOW TRACKING ==========\n")
        print(f"Experiment : {EXPERIMENT_NAME}")
        print(f"Run name   : {RUN_NAME}")
        print(f"Run ID     : {run.info.run_id}")
        print("Metrics, parameters and local artifacts logged successfully.")


# --------------------------------------------------
# 6. Main experiment
# --------------------------------------------------

def main():
    print("\n========== NONLINEAR MODEL SIGNAL AUDIT ==========\n")

    df = load_data()

    (
        X_train,
        X_test,
        y_train,
        y_test,
        train_df,
        test_df,
    ) = split_data(df)

    print(f"Total records : {len(df):,}")
    print(f"Training rows : {len(X_train):,}")
    print(f"Testing rows  : {len(X_test):,}")
    print(f"Features      : {len(FEATURES)}")
    print(f"Target        : {TARGET}")

    print("\nChronological split:")
    print(
        f"Train: {train_df['timestamp'].min()} to "
        f"{train_df['timestamp'].max()}"
    )
    print(
        f"Test : {test_df['timestamp'].min()} to "
        f"{test_df['timestamp'].max()}"
    )

    # Model 1: Mean prediction baseline

    baseline_predictions = np.full(
        shape=len(y_test),
        fill_value=y_train.mean()
    )

    baseline_result = evaluate_model(
        "Mean baseline",
        y_test,
        baseline_predictions
    )

    # Model 2: Linear regression

    linear_model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", LinearRegression()),
    ])

    linear_model.fit(X_train, y_train)
    linear_predictions = linear_model.predict(X_test)

    linear_result = evaluate_model(
        "Linear regression",
        y_test,
        linear_predictions
    )

    # Model 3: Extra Trees regression

    extra_trees_model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        (
            "model",
            ExtraTreesRegressor(**EXTRA_TREES_PARAMS),
        ),
    ])

    extra_trees_model.fit(X_train, y_train)
    extra_trees_predictions = extra_trees_model.predict(X_test)

    extra_trees_result = evaluate_model(
        "ExtraTrees regression",
        y_test,
        extra_trees_predictions
    )

    # Results

    results = [
        baseline_result,
        linear_result,
        extra_trees_result,
    ]

    results_df = pd.DataFrame(results)

    baseline_mae = baseline_result["mae"]
    baseline_rmse = baseline_result["rmse"]

    mae_improvement = (
        (baseline_mae - extra_trees_result["mae"])
        / baseline_mae
    ) * 100

    rmse_improvement = (
        (baseline_rmse - extra_trees_result["rmse"])
        / baseline_rmse
    ) * 100

    print("\n========== MODEL COMPARISON ==========\n")
    print(
        results_df.to_string(
            index=False,
            formatters={
                "mae": "{:.6f}".format,
                "rmse": "{:.6f}".format,
                "r2": "{:.6f}".format,
            },
        )
    )

    print("\n========== EXTRA TREES VS BASELINE ==========\n")
    print(f"MAE improvement : {mae_improvement:.4f}%")
    print(f"RMSE improvement: {rmse_improvement:.4f}%")

    # Feature importance (exploratory)

    fitted_model = extra_trees_model.named_steps["model"]

    importance_df = pd.DataFrame({
        "feature": FEATURES,
        "importance": fitted_model.feature_importances_,
    }).sort_values(
        "importance",
        ascending=False
    )

    print("\n========== TOP 10 FEATURE IMPORTANCES ==========\n")
    print(
        importance_df.head(10).to_string(
            index=False,
            formatters={"importance": "{:.6f}".format}
        )
    )

    # Save the existing audit report

    report_lines = [
        "NONLINEAR MODEL SIGNAL AUDIT",
        "=" * 60,
        f"Target: {TARGET}",
        f"Total records: {len(df)}",
        f"Training rows: {len(X_train)}",
        f"Testing rows: {len(X_test)}",
        f"Number of features: {len(FEATURES)}",
        f"Training period: {train_df['timestamp'].min()} to "
        f"{train_df['timestamp'].max()}",
        f"Testing period: {test_df['timestamp'].min()} to "
        f"{test_df['timestamp'].max()}",
        "",
        "FEATURES",
        "-" * 60,
        *FEATURES,
        "",
        "MODEL COMPARISON",
        "-" * 60,
        results_df.to_string(index=False),
        "",
        f"ExtraTrees MAE improvement vs baseline: {mae_improvement:.4f}%",
        f"ExtraTrees RMSE improvement vs baseline: {rmse_improvement:.4f}%",
        "",
        "TOP 10 EXTRA TREES FEATURE IMPORTANCES",
        "-" * 60,
        importance_df.head(10).to_string(index=False),
        "",
        "IMPORTANT CAVEATS",
        "-" * 60,
        "This is a diagnostic experiment, not a production model.",
        "No hyperparameter tuning was performed.",
        "Feature importance does not establish causation.",
        "Weak performance does not prove that the dataset is synthetic.",
        "Dataset provenance, target-generation methodology and entity "
        "semantics remain unverified.",
    ]

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        "\n".join(report_lines),
        encoding="utf-8"
    )

    print(f"\nReport saved to:\n{REPORT_PATH}")

    # Fingerprint and log the completed experiment.

        # Tracking is deliberately isolated from predictive audit completion.
    try:
        dataset_sha256 = calculate_dataset_sha256(DATA_PATH)

        log_experiment(
            df=df,
            train_df=train_df,
            test_df=test_df,
            results_df=results_df,
            importance_df=importance_df,
            mae_improvement=mae_improvement,
            rmse_improvement=rmse_improvement,
            dataset_sha256=dataset_sha256,
        )

    except Exception as tracking_error:
        print(
            "\nWARNING: Predictive audit completed, but MLflow logging failed: "
            f"{tracking_error}",
            file=sys.stderr,
        )

    print("\n========== AUDIT COMPLETED ==========\n")


if __name__ == "__main__":
    main()
