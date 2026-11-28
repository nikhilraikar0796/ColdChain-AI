# Phase 6 — Streamlit Frontend

## 1. Overview

Phase 6 introduces an enterprise-style Streamlit frontend for ColdChain-AI.

The frontend provides two primary capabilities:

1. An operations dashboard for monitoring historical cold-chain telemetry and risk indicators.
2. An AI assistant interface for querying the MCP-backed LangGraph agent and inspecting evidence-backed assessments.

The frontend communicates with the FastAPI backend. It does not access SQL Server directly.

## 2. Architecture

```text
                 Streamlit Frontend
                 http://127.0.0.1:8501
                          |
                          | HTTP Requests
                          v
                    FastAPI Backend
                 http://127.0.0.1:8000
                          |
                +---------+---------+
                |                   |
                v                   v
         Dashboard API         Chat API
                |                   |
                v                   v
          SQL Server          LangGraph Agent
                                    |
                                    v
                              MCP Client
                                    |
                                    v
                               MCP Server
                            127.0.0.1:8001
                                    |
                         +----------+----------+
                         |                     |
                         v                     v
                    SQL Tools              SOP Search
```

## 3. Frontend Structure

```text
frontend/
├── __init__.py
├── app.py
├── assets/
├── components/
│   ├── __init__.py
│   ├── chat.py
│   └── dashboard.py
├── services/
│   ├── __init__.py
│   └── api_client.py
└── styles/
    └── main.css
```

### Main components

| Component | Responsibility |
|---|---|
| app.py | Streamlit application entry point and navigation |
| components/dashboard.py | KPI cards, risk chart and recent telemetry |
| components/chat.py | AI chat, deterministic rule outcomes and evidence panels |
| services/api_client.py | FastAPI communication and API error handling |
| styles/main.css | Custom enterprise dark-theme styling |

## 4. Operations Dashboard

The dashboard retrieves its data through:

`GET /api/v1/dashboard`

It presents:

- Total telemetry records.
- Temperature readings above 4°C.
- Temperature readings below 0°C.
- Dataset average temperature.
- Dataset average delay probability.
- Risk classification distribution.
- Recent telemetry records.
- Historical dataset coverage.

### Data integrity

Full-dataset aggregate metrics are kept separate from the latest 20 telemetry records.

The dataset covers 1 January 2021 through 29 August 2024. These are historical records, not live shipment telemetry.

The dashboard uses the approved SQL Server view:

`agent_views.vw_telemetry_overview`

## 5. AI Assistant

The AI Assistant communicates with the existing FastAPI chat endpoint.

It supports:

- Natural-language cold-chain queries.
- Conversation continuity.
- Deterministic rule evaluations.
- Evidence and validation visibility.
- Verified source metadata.
- Missing-data limitations.

### Evidence and intelligence panels

The interface displays:

1. Evidence validation status.
2. Response validation status.
3. Deterministic rule evaluation summaries.
4. Individual rule outcomes.
5. Supporting evidence.
6. Missing-data limitations.
7. Verified source information.

Rule statuses are preserved exactly:

- `triggered`
- `not_triggered`
- `not_evaluable`

A `not_evaluable` result is not equivalent to `not_triggered`.

The interface does not claim that an operational action was executed merely because a rule recommends it.

## 6. Dashboard API

The dashboard endpoint:

`GET /api/v1/dashboard`

Returns:

- Full-dataset summary metrics.
- Risk distribution.
- Latest 20 telemetry records.
- Recent-record limit metadata.

Implementation location:

`app/api/routes/dashboard.py`

The endpoint uses the restricted database connection, serializes SQL-compatible values, logs internal failures and returns sanitized HTTP 503 responses when database access fails.

## 7. Technology Stack

| Technology | Purpose |
|---|---|
| Streamlit | Frontend framework |
| Plotly | Interactive visualizations |
| Pandas | Telemetry table preparation |
| Requests | Backend HTTP communication |
| FastAPI | Backend API |
| LangGraph | Agent orchestration |
| MCP | Tool integration |
| SQL Server | Telemetry data source |
| Groq | LLM inference |

## 8. Running the Application

Activate the project's virtual environment and start the following services in three separate terminals.

### Terminal 1 — MCP Server

```cmd
python -m app.mcp.server
```

### Terminal 2 — FastAPI Backend

```cmd
uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

### Terminal 3 — Streamlit Frontend

```cmd
python -m streamlit run frontend/app.py
```

Open:

`http://localhost:8501`

## 9. Verification

Phase 6 verification included:

- Dashboard API integration against SQL Server.
- Dashboard API success and sanitized-failure tests.
- Frontend Python compilation.
- Dashboard browser smoke test.
- AI assistant browser smoke test.
- Deterministic rule-result rendering.
- Evidence and response validation rendering.
- Streamlit deprecated parameter cleanup.
- Git whitespace validation.

Latest full automated test result:

**36 passed, 4 warnings.**

The warnings consist of three SWIG deprecation warnings and one LangChain MCP beta warning.

## 10. Known Limitations

1. The supplied dataset contains historical telemetry rather than live shipment updates.
2. Missing `cargo_category` and `port_name` can prevent evaluation of certain deterministic rules.
3. Rule recommendations do not establish that operational interventions were executed.
4. Dashboard metrics depend on SQL Server availability.
5. The frontend depends on the FastAPI and MCP services being available.

## 11. Phase 6 Completion

The core frontend implementation and functional smoke tests are complete.

Remaining project housekeeping includes final documentation review, Git change separation and milestone commit approval.