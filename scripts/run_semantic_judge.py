
"""Run the live Groq semantic evaluation and track results in MLflow."""

import sys
from pathlib import Path


# Make the repository root importable when this script is run directly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from app.evaluation.semantic_judge_tracking import (
    run_and_track_semantic_judge,
)


def main() -> None:
    print("=" * 65)
    print("COLDCHAIN-AI: SEMANTIC RESPONSE QUALITY EVALUATION")
    print("=" * 65)
    print("Evaluation mode: Live Groq LLM judge")
    print("Results destination: Local MLflow")
    print("")

    run_id = run_and_track_semantic_judge()

    print("")
    print("=" * 65)
    print("SEMANTIC EVALUATION COMPLETED")
    print(f"MLflow Run ID: {run_id}")
    print("=" * 65)


if __name__ == "__main__":
    main()
