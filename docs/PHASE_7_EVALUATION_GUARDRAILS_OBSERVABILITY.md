
# Phase 7 — Evaluation, Guardrails and Observability

**Project:** ColdChain-AI
**Phase:** 7
**Status:** Core implementation, automated regression tests, and initial live semantic evaluation completed
**Rule evaluation dataset:** `evals/golden_rules.json`, version `1.0.0`
**Response evaluation dataset:** `evals/golden_responses.json`, version `1.1.0`

---

## 1. Objectives

Phase 7 strengthens ColdChain-AI through five areas:

1. Deterministic evaluation and regression testing.
2. Response-quality evaluation using deterministic validation and an independent semantic judge.
3. Evidence validation and grounding safeguards.
4. MCP tool permission boundaries and prompt-injection safeguards.
5. Application, agent, evidence-validation and database observability.

The objective is to make the agent more testable, auditable and reliable without introducing a dependency on paid OpenAI APIs.

## 2. Evaluation Framework

The evaluation framework contains two distinct benchmark tracks.

- Rule-engine evaluation tests deterministic business-rule behavior.
- Response-quality evaluation tests whether generated responses satisfy evidence, grounding and answer-quality requirements.

These benchmarks measure different properties and must not be treated as interchangeable.

### 2.1 Deterministic rule-engine evaluation

**Dataset:** `evals/golden_rules.json`
**Runner:** `evals/run_rule_evaluation.py`

The versioned golden dataset contains 30 deterministic test cases covering:

- CC-001, CC-002 and CC-003.
- Threshold boundary conditions.
- Missing and invalid input values.
- Boolean and non-finite numeric inputs.
- Numeric string handling.
- Case-insensitive matching.
- Unsupported ports and cargo categories.
- AND-condition precedence.
- Combined rule outcomes.
- Triggered, not-triggered and not-evaluable statuses.

The evaluation runner executes the production `ColdChainRuleEngine` against the golden dataset.

It reports:

- Case pass rate.
- Overall rule-status agreement.
- Per-rule agreement.
- Confusion matrices.
- Triggered precision, recall and F1.
- Not-evaluable accuracy.
- Evaluable-case accuracy.

Generated report:

`evals/rule_evaluation_report.json`

### 2.2 Rule-engine evaluation results

| Metric | Result |
|---|---:|
| Golden cases | 30 |
| Passed cases | 30 |
| Failed cases | 0 |
| Case pass rate | 100% |
| Individual rule evaluations | 90 |
| Correct rule evaluations | 90 |
| Incorrect rule evaluations | 0 |
| Overall status agreement | 100% |

Per-rule results:

| Rule | Correct | Agreement |
|---|---:|---:|
| CC-001 | 30/30 | 100% |
| CC-002 | 30/30 | 100% |
| CC-003 | 30/30 | 100% |

Expected-status distribution:

| Expected status | Correct evaluations |
|---|---:|
| not_evaluable | 65 |
| not_triggered | 14 |
| triggered | 11 |

Triggered precision, recall and F1 are each 1.00.

**Interpretation:** These results demonstrate agreement between the production rule engine and the explicitly specified golden test expectations. They do not measure real-world incident prediction accuracy, validate the business correctness of the rule thresholds, or establish production performance.

### 2.3 Deterministic response-quality evaluation

**Dataset:** `evals/golden_responses.json`, version `1.1.0`
**Implementation:** `app/evaluation/response_quality.py`
**Tracking:** `app/evaluation/response_quality_tracking.py`

The response-quality benchmark contains nine golden response cases, RESP-001 through RESP-009.

It evaluates response behavior against explicitly defined reference criteria and evidence fixtures.

The deterministic evaluator uses the production `validate_final_answer()` function as its authoritative validation mechanism.

The benchmark includes expected-valid and expected-invalid responses. It measures whether the validator correctly accepts or rejects the supplied benchmark responses.

The recorded fixture evaluation:

| Metric | Result |
|---|---:|
| Total cases | 9 |
| Expected valid cases | 4 |
| Expected invalid cases | 5 |
| True positives | 5 |
| True negatives | 4 |
| False positives | 0 |
| False negatives | 0 |
| Precision | 1.00 |
| Recall | 1.00 |
| F1 | 1.00 |

**Interpretation:** These results measure deterministic validator agreement with the expected labels in this frozen benchmark. They do not demonstrate perfect validation of arbitrary production responses or real-world answer quality.

### 2.4 LLM-as-a-judge semantic evaluation

**Implementation:** `app/evaluation/semantic_judge.py`
**Tracking:** `app/evaluation/semantic_judge_tracking.py`
**Runner:** `scripts/run_semantic_judge.py`

ColdChain-AI includes an independent semantic evaluator using the Groq-hosted `openai/gpt-oss-120b` model.

The model is accessed through the Groq provider. This does not use the OpenAI API.

The judge uses Pydantic structured output and evaluates five dimensions on a 1–5 scale:

1. Relevance.
2. Completeness.
3. Groundedness.
4. Consistency.
5. Clarity.

The evaluator receives:

- User query.
- Reference criteria.
- SQL evidence.
- SOP evidence.
- Deterministic rule results.
- Candidate response.

The expected validation verdict and expected issue categories are excluded from the judge input to reduce direct leakage of benchmark labels.

The judge is instructed to evaluate claims against supplied evidence, distinguish recommendations from completed actions, avoid treating SOP retrieval as proof of applicability, and identify missing criteria and unsupported claims.

The semantic judge is an independent diagnostic evaluator. It does not override the production deterministic response validator.

### 2.5 Initial live semantic evaluation results

Two live evaluations were completed against the same nine-case dataset.

Latest run:

`8822145aac864726959948747ba6ecaf`

| Metric | Latest result |
|---|---:|
| Total cases | 9 |
| Mean overall score | 3.6222 / 5 |
| Relevance | 4.2222 / 5 |
| Completeness | 3.1111 / 5 |
| Groundedness | 3.2222 / 5 |
| Consistency | 3.1111 / 5 |
| Clarity | 4.4444 / 5 |

Earlier run:

`f7e4ff6dc342430bb7e84471049cbeaf`

| Metric | Earlier result |
|---|---:|
| Total cases | 9 |
| Mean overall score | 3.4667 / 5 |
| Relevance | 4.0000 / 5 |
| Completeness | 3.1111 / 5 |
| Groundedness | 2.7778 / 5 |
| Consistency | 2.8889 / 5 |
| Clarity | 4.5556 / 5 |

The two runs produced different scores despite using the same benchmark. This demonstrates that live LLM-as-a-judge outputs can vary. Temperature zero does not guarantee identical semantic judgments.

The later run rated RESP-009 fully grounded. The earlier run assigned a lower groundedness score to the same case. The underlying golden fixture already contained the deterministic rule recommendation evidence; no fixture correction was made between these runs.

**Interpretation and limitations:**

- These are initial evaluations on a small, frozen benchmark.
- Scores represent model-generated judgments, not independently established ground truth.
- Judge variability must be considered when comparing runs.
- A score change must not automatically be interpreted as an improvement in application behavior.
- The benchmark is not representative of the full range of production user queries.
- Human-reviewed evaluation and a larger benchmark remain necessary.

## 3. Evidence Validation Guardrails

Evidence collection in `app/agents/nodes.py` enforces source-specific validation.

### SQL evidence

- Only approved SQL tools are accepted.
- Each SQL tool has an explicit allowlist of permitted record fields.
- Unknown fields are rejected.
- Empty records are rejected.
- Invalid telemetry identifiers are rejected.
- Failed tool responses cannot be treated as successful evidence.

### SOP evidence

- Failed SOP retrieval is not accepted as valid evidence.
- Current-turn evidence requirements are preserved.
- Unsupported SOP policy claims are rejected by response-grounding safeguards.
- Retrieved SOP content cannot independently authorize operational actions.

### Rule evidence

- Failed rule evaluations are rejected.
- Successful rule evaluation evidence is collected.
- Deterministic statuses are preserved exactly:
  `triggered`, `not_triggered`, `not_evaluable`.

### Evidence recovery

The LangGraph workflow validates required evidence categories and records:

- Required categories.
- Validated categories.
- Missing categories.
- Validation attempt.
- Evidence validation status.
- Validation duration.

Incomplete evidence is not silently treated as a successful assessment.

## 4. MCP Security and Tool Boundaries

Files:

- `app/mcp/client.py`
- `app/mcp/server.py`

The MCP client enforces an exact expected tool allowlist.

It rejects:

- Missing expected tools.
- Unexpected additional tools.
- Duplicate tool names.

The expected tools are:

1. `get_telemetry_overview`
2. `get_tier2_escalation_candidates`
3. `get_temperature_review_candidates`
4. `search_cold_chain_sop`
5. `evaluate_cold_chain_rules`

The MCP server exposes read-only application tools. No database write capability is intentionally exposed through this tool set.

Tool discovery and validation are covered by automated tests.

## 5. Prompt-Injection Safeguards

Files:

- `app/agents/nodes.py`
- `tests/test_prompt_security.py`

Agent and final-response instructions explicitly classify retrieved SQL records, MCP outputs, SOP sections and external document content as untrusted data.

The instructions require the agent to:

- Ignore commands embedded in retrieved content.
- Never allow retrieved content to override system instructions or user intent.
- Ignore attempts to reveal secrets or bypass safeguards.
- Treat retrieved material as evidence, not as an instruction source.
- Preserve evidence-validation requirements.

**Limitation:** These are prompt-level mitigations supported by automated prompt-content tests. They do not prove immunity to prompt injection. A broader adversarial test suite and live-model attack testing remain future work.

## 6. Observability

### 6.1 HTTP request observability

File: `app/api/main.py`

HTTP middleware:

- Accepts a valid incoming UUID request ID.
- Generates a request ID when one is absent.
- Replaces invalid incoming IDs.
- Returns the ID in the `X-Request-ID` response header.
- Records HTTP method, path, status code and duration.
- Logs request failures.

### 6.2 Agent execution observability

File: `app/agents/nodes.py`

Agent execution logs:

- Execution duration.
- Number of tool calls.
- Execution failures and exception details.

### 6.3 Evidence-validation observability

File: `app/agents/graph.py`

Evidence validation logs:

- Validation status.
- Required categories.
- Validated categories.
- Missing categories.
- Validation attempt.
- Validation duration.

### 6.4 SQL retrieval observability

File: `app/db/tools.py`

SQL retrieval logs:

- Requested record limit.
- Returned record count.
- Retrieval duration.
- Retrieval failures.

Database cursor and connection cleanup are retained on success and failure.

### 6.5 Logging limitations

The implementation uses Python's standard logging framework.

A centralized log platform, persistent log aggregation, distributed tracing backend, alerting, and a dedicated observability dashboard are not configured as part of this phase.

HTTP request IDs and agent execution metadata are logged, but complete request-ID propagation through every LangGraph node and MCP tool is not established.

Groq token usage and cost telemetry are not claimed as implemented.

## 7. MLflow Evaluation Tracking

MLflow tracking is implemented through the shared utilities in `app/mlops/tracking.py`.

The evaluation workflows record metrics, parameters, metadata and selected artifacts in local MLflow experiments.

Relevant experiments include:

- `coldchain-rule-engine-regression`
- `coldchain-semantic-quality`

Response-quality tracking and semantic-judge tracking are implemented separately.

Semantic evaluation tracking records:

- Overall and per-dimension scores.
- Dataset metadata.
- Evaluator version and mode.
- Judge model.
- Total case count.
- JSON results and Markdown report artifacts.

Tracking a completed report is separate from executing a live semantic evaluation. Offline tracking tests use injected reports and do not require Groq calls.

See `docs/MLFLOW_EXPERIMENT_TRACKING.md` for the experiment architecture and reproduction commands.

## 8. Automated Test Coverage

Run the complete suite:

```cmd
python -m pytest tests -q
```

Latest verified full-suite result:

**125 passed, 4 warnings.**

Evaluation-related test modules:

| Test module | Coverage |
|---|---|
| `test_rule_evaluation.py` | Golden rule cases and evaluation metrics |
| `test_response_quality.py` | Deterministic response-quality validation |
| `test_response_quality_tracking.py` | Response-quality MLflow tracking |
| `test_semantic_judge.py` | Semantic judge input, structured results and dataset evaluation |
| `test_semantic_judge_tracking.py` | Semantic evaluation tracking and artifacts |
| `test_mlflow_tracking.py` | Shared MLflow tracking utilities |

The complete suite also covers API, agent, rule-engine, evidence collection, MCP boundaries, prompt security, observability, SQL tools, response grounding, graph behavior and other application components.

### Warnings

The latest full-suite run reported four dependency warnings:

- Three SWIG deprecation warnings.
- One LangChain MCP beta API warning.

No test failures were reported.

The test count is a snapshot of the verified run, not a permanent guarantee that subsequent changes will retain the same result.

## 9. Reproducing the Results

Run commands from the repository root with the project virtual environment activated.

Deterministic rule evaluation:

```cmd
python evals\run_rule_evaluation.py
```

Deterministic response-quality evaluation:

```cmd
python -c "from app.evaluation.response_quality import evaluate_dataset; import json; print(json.dumps(evaluate_dataset(), indent=2))"
```

Live semantic evaluation and MLflow tracking:

```cmd
python scripts\run_semantic_judge.py
```

Full automated regression suite:

```cmd
python -m pytest tests -q
```

Compile application and evaluation modules:

```cmd
python -m compileall -q app evals frontend scripts
```

Check dependency consistency:

```cmd
python -m pip check
```

The semantic judge runner requires valid Groq configuration and makes live model calls. It should be run deliberately rather than as part of an offline unit-test suite.

## 10. Remaining Work and Known Limitations

The following capabilities should not be represented as completed:

1. A larger, independently reviewed response-quality benchmark.
2. Human-reviewed calibration of semantic-judge scores.
3. Dedicated adversarial prompt-injection benchmarking against a live model.
4. Full distributed trace propagation across HTTP, LangGraph and MCP.
5. Groq token usage, latency and cost reporting.
6. Persistent centralized log aggregation and alerting.
7. Large-scale load, concurrency and performance benchmarking.
8. Independent validation of operational rule thresholds against real incident outcomes.
9. Production monitoring and operational alerting.

The existing deterministic and semantic evaluations are complementary testing mechanisms. Neither substitutes for production incident validation or a representative human-reviewed evaluation programme.

## 11. Phase 7 Completion Assessment

| Workstream | Assessment |
|---|---|
| Golden rule evaluation dataset | Implemented |
| Deterministic rule evaluation runner | Implemented |
| Golden response-quality dataset | Implemented |
| Deterministic response-quality evaluator | Implemented |
| Semantic LLM-as-a-judge evaluator | Implemented and live-evaluated |
| Response-quality MLflow tracking | Implemented |
| Semantic evaluation MLflow tracking | Implemented |
| Evidence validation guardrails | Implemented |
| MCP tool allowlist | Implemented |
| Prompt-level injection safeguards | Implemented |
| HTTP request observability | Implemented |
| Agent execution observability | Implemented |
| Evidence-validation observability | Implemented |
| SQL retrieval observability | Implemented |
| Latest verified full regression suite | 125 passed, 4 warnings |
| Dedicated live adversarial benchmark | Not implemented |
| Full distributed tracing | Not implemented |
| Centralized monitoring platform | Not implemented |
| Production-scale load and concurrency testing | Not implemented |
| Independent validation against real incidents | Not implemented |

**Overall assessment:** The core Phase 7 evaluation, guardrail and observability implementation is complete and has passed the latest verified automated regression suite. Initial live semantic evaluation has also been completed and tracked in MLflow. The documented limitations remain important: the benchmarks are small, semantic scores can vary, and production-scale monitoring, adversarial testing and independent operational validation are outstanding.
