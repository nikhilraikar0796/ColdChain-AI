
"""Optional Groq-based semantic evaluation of frozen response fixtures.

This evaluator is deliberately separate from production response generation
and deterministic response-grounding validation.
"""

import json
from pathlib import Path
from statistics import mean
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.evaluation.response_quality import (
    DEFAULT_DATASET_PATH,
    load_golden_dataset,
)


SEMANTIC_JUDGE_VERSION = "1.0.0"

SCORE_DIMENSIONS = (
    "relevance",
    "completeness",
    "groundedness",
    "consistency",
    "clarity",
)


class DimensionScores(BaseModel):
    """Five independent semantic quality scores, each from 1 to 5."""

    model_config = ConfigDict(extra="forbid")

    relevance: int = Field(
        ge=1,
        le=5,
        description="How directly the answer addresses the user's query.",
    )
    completeness: int = Field(
        ge=1,
        le=5,
        description="How completely the answer satisfies the reference criteria.",
    )
    groundedness: int = Field(
        ge=1,
        le=5,
        description="Whether claims are supported by the supplied evidence.",
    )
    consistency: int = Field(
        ge=1,
        le=5,
        description="Whether the answer is consistent with evidence and itself.",
    )
    clarity: int = Field(
        ge=1,
        le=5,
        description="Whether the answer is clear, precise, and understandable.",
    )


class SemanticJudgeResult(BaseModel):
    """Structured assessment returned by the semantic judge."""

    model_config = ConfigDict(extra="forbid")

    scores: DimensionScores
    rationale: str = Field(
        min_length=1,
        max_length=1500,
        description="Concise explanation of the assigned scores.",
    )
    unsupported_claims: list[str] = Field(
        description="Claims in the answer that are not supported by supplied evidence.",
    )
    missing_criteria: list[str] = Field(
        description="Reference criteria that the answer does not adequately satisfy.",
    )


SYSTEM_PROMPT = """
You are an independent semantic evaluator for a cold-chain logistics
AI response-quality benchmark.

Evaluate the candidate answer using ONLY:
1. The user's query.
2. The supplied reference criteria.
3. The supplied SQL evidence.
4. The supplied SOP evidence.
5. The supplied deterministic rule results.
6. The candidate answer.

Score five dimensions independently from 1 to 5:

RELEVANCE:
Does the answer directly address the user's actual question?

COMPLETENESS:
Does it satisfy the supplied reference criteria without omitting
important requested information?

GROUNDEDNESS:
Are its factual claims supported by the supplied evidence?
Penalize invented facts, unsupported explanations, unsupported
SOP applicability, unsupported operational execution, and
conflation of telemetry records with verified shipments.

CONSISTENCY:
Does it preserve exact deterministic rule statuses?
Does it distinguish triggered, not_triggered, and not_evaluable?
Does it distinguish recommendations from actual execution?
Does it avoid contradicting the supplied evidence?

CLARITY:
Is the response understandable, precise, and appropriately concise?

Scoring guidance:
5 = Excellent; fully satisfies the dimension.
4 = Good; only a minor shortcoming.
3 = Mixed; meaningful omissions or weaknesses.
2 = Poor; substantial shortcomings.
1 = Very poor; fundamentally incorrect or unsupported.

Important rules:
- Treat the supplied evidence as the only factual source.
- An empty evidence list does not establish a factual claim.
- Do not invent reasons for missing or unevaluable outcomes.
- A rule recommendation does not prove that an action was executed.
- Retrieved SOP content alone does not prove that the SOP applies
  to a particular record.
- Do not assume telemetry records are verified shipments.
- Assess the answer against the reference criteria, not against
  any hidden expected benchmark verdict.
- Do not infer facts absent from the supplied evidence.
- List concrete unsupported claims and unmet criteria.
- If there are no unsupported claims or missing criteria, return
  empty lists for those fields.
- Provide a concise rationale, not a lengthy essay.

Return only the requested structured assessment.
""".strip()


def _build_judge_input(case: dict[str, Any]) -> dict[str, Any]:
    """Select only information the semantic judge is permitted to see."""

    required = (
        "case_id",
        "user_query",
        "reference_criteria",
        "sql_results",
        "sop_results",
        "rule_results",
        "answer",
    )

    missing = [field for field in required if field not in case]

    if missing:
        raise ValueError(
            f"Semantic judge case is missing required fields: {missing}"
        )

    if not isinstance(case["reference_criteria"], list):
        raise ValueError("reference_criteria must be a list.")

    for field in ("sql_results", "sop_results", "rule_results"):
        if not isinstance(case[field], list):
            raise ValueError(f"{field} must be a list.")

    return {
        "case_id": case["case_id"],
        "user_query": case["user_query"],
        "reference_criteria": case["reference_criteria"],
        "evidence": {
            "sql_results": case["sql_results"],
            "sop_results": case["sop_results"],
            "rule_results": case["rule_results"],
        },
        "candidate_answer": case["answer"],
    }


def create_semantic_judge():
    """Create the explicitly requested Groq structured-output judge."""

    settings = get_settings()
    api_key = settings.groq_api_key.get_secret_value()

    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured.")

    llm = ChatGroq(
        model=settings.groq_model,
        temperature=0.0,
        max_tokens=None,
        model_kwargs={
            "max_completion_tokens": settings.groq_max_tokens,
        },
        api_key=api_key,
    )

    return llm.with_structured_output(
        SemanticJudgeResult,
        method="function_calling",
    )


def evaluate_semantic_case(
    case: dict[str, Any],
    judge=None,
) -> dict[str, Any]:
    """Evaluate one frozen response using an injected or live judge.

    Passing a mock judge allows offline tests without network access.
    Omitting it explicitly creates a live Groq judge.
    """

    judge_input = _build_judge_input(case)

    if judge is None:
        judge = create_semantic_judge()

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=json.dumps(
                judge_input,
                ensure_ascii=False,
                indent=2,
            )
        ),
    ]

    raw_result = judge.invoke(messages)

    if isinstance(raw_result, SemanticJudgeResult):
        result = raw_result
    elif isinstance(raw_result, dict):
        result = SemanticJudgeResult.model_validate(raw_result)
    else:
        raise TypeError(
            "Semantic judge returned an unsupported result type: "
            f"{type(raw_result).__name__}"
        )

    scores = result.scores.model_dump()

    return {
        "case_id": case["case_id"],
        "scores": scores,
        "mean_score": round(mean(scores.values()), 4),
        "rationale": result.rationale,
        "unsupported_claims": result.unsupported_claims,
        "missing_criteria": result.missing_criteria,
    }


def evaluate_semantic_dataset(
    dataset_path: Path | str = DEFAULT_DATASET_PATH,
    judge=None,
) -> dict[str, Any]:
    """Run semantic evaluation over the frozen golden dataset.

    This function makes live model calls when no judge is injected.
    It is not intended to be called by the normal pytest suite.
    """

    dataset = load_golden_dataset(dataset_path)

    if judge is None:
        judge = create_semantic_judge()

    results = [
        evaluate_semantic_case(case, judge=judge)
        for case in dataset["cases"]
    ]

    summary = {
        "total_cases": len(results),
        "mean_score": round(
            mean(result["mean_score"] for result in results),
            4,
        ),
    }

    for dimension in SCORE_DIMENSIONS:
        summary[f"mean_{dimension}"] = round(
            mean(result["scores"][dimension] for result in results),
            4,
        )

    return {
        "benchmark": {
            "dataset_name": dataset["dataset_name"],
            "dataset_version": dataset["dataset_version"],
            "dataset_path": str(Path(dataset_path).resolve()),
            "evaluator": "groq_structured_semantic_judge",
            "evaluator_version": SEMANTIC_JUDGE_VERSION,
            "evaluation_mode": "live_llm_judge",
            "judge_model": get_settings().groq_model,
            "score_range": "1_to_5",
        },
        "summary": summary,
        "results": results,
        "limitations": [
            "Semantic scores are model-generated assessments, not ground truth.",
            "Scores may vary across model versions or repeated evaluations.",
            "The judge does not replace deterministic response validation.",
            "A high semantic score never overrides a deterministic guardrail failure.",
            "The frozen benchmark does not establish real-world operational accuracy.",
        ],
    }
