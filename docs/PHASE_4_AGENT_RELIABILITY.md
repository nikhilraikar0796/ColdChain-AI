# Phase 4 – AI Agent Development: Reliability and Conversation Management

## 1. Overview

Phase 4 develops ColdChain-AI from a basic tool-calling workflow into a more reliable, stateful and evidence-oriented LangGraph application.

The implementation focuses on:

- LangGraph agent orchestration.
- Groq-powered LLM integration.
- SQL Server and SOP retrieval.
- Deterministic cold-chain rule evaluation.
- Evidence validation and targeted recovery.
- Current-turn evidence isolation.
- Response grounding and evidence-based fallbacks.
- Conversation memory and session isolation.
- Tool failure handling and bounded LLM retries.
- Automated regression testing.

The objective is to ensure that generated answers remain consistent with available evidence and clearly communicate missing information and operational limitations.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Agent orchestration | LangGraph |
| LLM provider | Groq |
| LLM integration | LangChain Groq |
| LLM model | openai/gpt-oss-120b |
| Database | Microsoft SQL Server |
| Database connectivity | pyodbc |
| SOP retrieval | Local FAISS vector store |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| Embedding dimensions | 384 |
| Conversation checkpointing | LangGraph InMemorySaver |
| Application language | Python |

## 3. Agent Architecture

The agent uses a stateful LangGraph workflow.

### Graph nodes

1. **Agent:** Interprets the request and decides whether tools are required.
2. **Tools:** Executes the selected tools.
3. **Validate Evidence:** Checks whether the required evidence has been collected.
4. **Recover:** Attempts targeted evidence retrieval when validation identifies missing evidence.
5. **Response:** Generates the final answer using available evidence and response instructions.

The graph uses a recursion limit of 15 and permits a maximum of two evidence-validation attempts.

The workflow supports direct answers when external evidence is not required.

## 4. Evidence Sources and Agent Tools

### 4.1 SQL Server tools

The agent accesses approved semantic views:

- `agent_views.vw_telemetry_overview`
- `agent_views.vw_tier2_escalation_candidates`
- `agent_views.vw_temperature_review_candidates`

The corresponding tools are:

- `get_telemetry_overview`
- `get_tier2_escalation_candidates`
- `get_temperature_review_candidates`

Database access uses a restricted application login. The agent does not receive unrestricted raw-table access or database write permissions.

### 4.2 SOP retrieval

The agent uses `search_cold_chain_sop` to retrieve relevant sections from `Cold_Chain_IncidentSOP_v2.md`.

The current SOP version is v2.4.

The retrieval pipeline uses local FAISS storage and sentence-transformer embeddings.

Retrieved metadata includes:

- Source document.
- Document version.
- Effective date.
- Section number.
- Section title.
- Similarity score.

A minimum similarity threshold of 0.38 is applied before retrieved sections are returned.

### 4.3 Deterministic rule evaluation

The agent integrates `evaluate_cold_chain_rules` through the application's deterministic rule engine.

The rule engine evaluates cold-chain conditions without delegating rule calculations or status decisions to the LLM.

Rule outcomes are preserved using three explicit statuses:

- `triggered`
- `not_triggered`
- `not_evaluable`

Missing required attributes result in `not_evaluable`, rather than an assumed result.

The final response must preserve these statuses and must not reinterpret them as operational actions already executed.

## 5. Evidence Validation and Recovery

The evidence-validation workflow checks whether the evidence required by the current request has been collected.

When required evidence is missing:

1. The validation node identifies missing evidence categories.
2. A recovery instruction identifies the missing evidence.
3. The agent receives another opportunity to retrieve the required information.
4. Evidence validation runs again.
5. The graph proceeds to response generation when validation succeeds or the retry limit is reached.

The bounded retry mechanism prevents indefinite recovery loops.

Validation diagnostics are also made available to the final response-generation process.

## 6. Current-Turn Evidence Isolation

The implementation separates historical conversation context from current-turn evidence.

At the beginning of each turn, the workflow records `turn_start_index`.

The evidence collector processes messages belonging to the current turn and excludes historical tool results.

It also filters unsuccessful, malformed, empty and not-found tool responses.

This prevents an earlier SQL result, SOP retrieval or rule evaluation from being incorrectly reused as fresh evidence for a later question.

The implementation preserves relevant conversation history separately from the evidence used to ground the current answer.

## 7. Response Grounding and Fallbacks

The response-generation process uses current-turn evidence and source metadata to generate an answer.

The response-grounding layer checks for:

- Unsupported SOP applicability claims.
- Incorrect or missing deterministic rule statuses.
- Unsupported claims that operational actions were executed.
- Unsupported citation markers.
- Responses that violate evaluation-only request constraints.
- Claims that go beyond available evidence.

When a generated response fails grounding validation, the application can replace it with an evidence-based fallback.

The fallback logic preserves available SQL, SOP and deterministic rule evidence while communicating missing information and limitations.

A dedicated temperature-review fallback is also implemented.

Fallback responses are intended to be safer alternatives to unsupported LLM-generated answers; they do not independently establish facts that are absent from the underlying evidence.

## 8. SOP Applicability Safeguards

The application distinguishes between describing a general SOP procedure and claiming that the procedure applies to a particular shipment.

For example, the temperature procedure concerns fresh perishables maintained between 0°C and 4°C.

A reading above 4°C alone does not establish that the cargo is fresh perishable.

Similarly, a port-congestion procedure requires evidence identifying the relevant port.

When attributes such as `cargo_category` or `port_name` are unavailable, the agent must communicate that applicability cannot be confirmed.

The application must not convert missing information into an unsupported operational conclusion.

## 9. Conversation Memory and Session Isolation

The LangGraph workflow maintains conversation state using thread identifiers.

The implementation supports:

- Retention of relevant conversation history.
- Follow-up questions within a conversation.
- Isolation between separate conversation threads.
- Prevention of duplicate messages.
- Separation of historical context from current-turn tool evidence.

The current implementation uses `InMemorySaver`.

Consequently, checkpoints are not durable across application restarts. Persistent checkpoint storage remains a future improvement.

## 10. Failure Handling and LLM Retries

### SQL and SOP failures

The implementation handles tool failures without treating unsuccessful operations as successful evidence.

Tested failure scenarios include:

- Database connection failures.
- SQL query execution failures.
- SQL fetch failures.
- Cursor and connection cleanup.
- SOP vector-store failures.
- Malformed SOP metadata.
- Empty retrieval results.

### Groq rate-limit handling

The Groq integration includes bounded retry handling for supported rate-limit conditions.

The implementation includes:

- A maximum of three LLM attempts.
- Retry-After handling when available.
- Parsing retry delays from rate-limit messages.
- Exponential fallback delay.
- A maximum retry delay of 60 seconds.
- Failure propagation after retry exhaustion.
- No automatic retry for unrelated exception types.

## 11. Regression Testing

The complete automated test runner discovers and executes test scripts under `scripts/` sequentially.

The test coverage includes the following areas:

| Area | Coverage |
|---|---|
| Agent permissions | Restricted database access |
| Database connectivity | SQL Server connection |
| SQL integration | Semantic-view tools and SQL failures |
| SOP pipeline | Document loading, embeddings and retrieval |
| SOP reliability | Relevance filtering, edge cases and failures |
| Deterministic rules | Rule evaluation and agent integration |
| Evidence collection | Evidence quality and source attribution |
| Evidence isolation | Current-turn and historical evidence separation |
| Evidence validation | Required evidence checks |
| Recovery | Targeted recovery and retry limits |
| Response grounding | Unsupported claims and fallback responses |
| Applicability safeguards | Cargo and port evidence requirements |
| Conversation management | Context and session isolation |
| Graph reliability | Recursion and integrated workflows |
| LLM integration | Groq connectivity and agent workflows |

### Latest full-suite verification

The latest full execution completed successfully:

| Result | Count |
|---|---:|
| Test scripts discovered | 37 |
| Passed | 37 |
| Failed | 0 |
| Blocked | 0 |
| Timed out | 0 |
| Runner errors | 0 |
| Interrupted | 0 |
| Skipped | 0 |

**Overall result: 37/37 test scripts passed.**

The result is recorded in `scripts_test_results.txt`.

The test runner also includes rate-limit detection and incremental report saving so that provider quota exhaustion is not mistaken for an application-code failure.

## 12. Known Limitations

1. Conversation checkpoints currently use `InMemorySaver` and are not durable across application restarts.
2. Persistent conversation storage has not yet been implemented.
3. Missing source-data attributes can prevent confirmation of specific SOP applicability.
4. Pattern-based response validation cannot guarantee detection of every possible unsupported statement.
5. LLM-dependent workflows require Groq availability and sufficient provider quota.
6. The agent provides evidence-based information and recommendations; it does not directly execute logistics operations.
7. Database evidence quality remains dependent on the underlying source data.

## 13. Future Improvements

Potential improvements include:

- Persistent LangGraph checkpoint storage.
- Stronger structured evidence schemas.
- More comprehensive rule-result and telemetry-ID association validation.
- Additional adversarial and regression tests.
- Automated response-grounding evaluation.
- Observability for tool execution, validation and recovery.
- Further operational safety and auditability improvements.

## 14. Phase Status

**Phase 4 – AI Agent Development: Reliability and conversation-management implementation completed.**

The latest full regression run passed all 37 test scripts.

Persistent checkpoint storage and additional hardening remain future improvements.

**Next planned phase: Phase 5 – FastAPI Backend.**
