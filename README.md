# ColdChain-AI

**An Agentic AI Operations Intelligence and Decision Support System for Cold-Chain Logistics**

ColdChain-AI is an end-to-end engineering project that combines data engineering, SQL-based analytics, retrieval-augmented generation (RAG), deterministic business rules, and agentic AI to support cold-chain logistics operations.

It provides a conversational interface and operations dashboard for examining historical shipment telemetry, evaluating cold-chain business rules, and retrieving relevant operational procedures.

The project emphasizes evidence-grounded responses, controlled database access, explicit handling of missing information, and reliable agent execution.

> **Project status:** Phases 0–7 implemented. Deployment and production hardening remain future work.

---

## 1. Problem Statement

Cold-chain logistics operations involve multiple sources of operational information, including:

- Shipment telemetry and IoT temperature measurements.
- Delivery delay and disruption indicators.
- Port congestion and transportation conditions.
- Operational risk classifications.
- Standard operating procedures (SOPs).

Interpreting these sources independently can make it difficult to identify operational exceptions and determine which procedures may apply.

ColdChain-AI explores how a controlled AI agent can combine structured operational data, deterministic business rules, and policy retrieval to support evidence-based operational analysis.

## 2. Project Objectives

- Build a validated data-processing pipeline for logistics telemetry.
- Store operational records in Microsoft SQL Server.
- Provide a restricted, read-only semantic SQL layer for AI access.
- Implement deterministic cold-chain business rules.
- Retrieve relevant SOP sections using local embeddings and FAISS.
- Build a tool-using AI agent with LangGraph.
- Integrate agent capabilities through the Model Context Protocol (MCP).
- Expose versioned APIs using FastAPI.
- Develop an interactive Streamlit operations dashboard.
- Implement evidence validation, response grounding, and failure handling.
- Evaluate deterministic rule behavior and automated application tests.

## 3. System Architecture

```mermaid
flowchart TD
    A[Shipment Telemetry Dataset] --> B[Data Validation and Processing]
    B --> C[Microsoft SQL Server]

    C --> D[Restricted Semantic SQL Views]
    C --> E[Deterministic Rule Engine]

    F[Operational SOP Document] --> G[Document Processing]
    G --> H[Sentence Transformers]
    H --> I[FAISS Vector Store]

    D --> J[MCP Server]
    E --> J
    I --> J

    J --> K[MCP Client and LangChain Tools]
    K --> L[LangGraph Agent]

    M[Groq LLM] <--> L
    L --> N[Evidence Validation and Response Grounding]

    N --> O[FastAPI Backend]
    O --> P[Streamlit Frontend]
    O --> Q[Dashboard API]
```

### Request lifecycle

1. A user submits an operational question through the Streamlit interface.
2. The frontend sends the request to the FastAPI backend.
3. LangGraph orchestrates the agent workflow.
4. The agent selects appropriate tools based on the request.
5. MCP exposes approved SQL, SOP retrieval, and rule-evaluation capabilities.
6. Evidence validation checks whether the required information has been obtained.
7. The response layer generates a grounded answer or an appropriate fallback.
8. The API returns the answer, supporting evidence, source information, and validation diagnostics.

## 4. Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| Data processing | Pandas, NumPy, SciPy |
| Database | Microsoft SQL Server |
| Database connectivity | pyodbc, SQLAlchemy |
| Backend | FastAPI, Uvicorn |
| Agent orchestration | LangGraph |
| LLM integration | LangChain, LangChain-Groq |
| LLM provider | Groq |
| Model | `openai/gpt-oss-120b` |
| Tool integration | Model Context Protocol (MCP), FastMCP |
| Embeddings | Sentence Transformers |
| Vector search | FAISS |
| Frontend | Streamlit |
| Visualization | Plotly |
| Validation | Pydantic |
| Testing | Pytest |
| Experiment tracking | MLflow (local SQLite and filesystem artifacts) |
| Container runtime | Docker (SQL Server environment) |
| Version control | Git and GitHub |

The project uses Groq for LLM inference and local sentence-transformer embeddings for SOP retrieval. It does not require a paid OpenAI API integration.

## 5. Core Components

### 5.1 Data Engineering

The initial logistics dataset contains approximately 32,065 records and 26 columns.

The data-processing workflow includes:

- Dataset inspection and profiling.
- Numeric and timestamp validation.
- Missing-value and duplicate checks.
- Business-rule validation.
- Data cleaning and preparation.
- SQL Server ingestion.

The ingestion process uses normalized record values and SHA-256 hashes to identify previously ingested records and support safe reruns.

### 5.2 SQL Server and Semantic Data Layer

The database stores shipment telemetry in:

`dbo.shipment_telemetry`

The application does not receive unrestricted access to the underlying table.

Instead, it uses three approved semantic views:

| View | Purpose |
|---|---|
| `agent_views.vw_telemetry_overview` | General telemetry analysis |
| `agent_views.vw_tier2_escalation_candidates` | Records matching the Tier 2 escalation condition |
| `agent_views.vw_temperature_review_candidates` | Records with temperature above 4°C |

A dedicated SQL Server login, `coldchain_agent_login`, is configured with SELECT access to the `agent_views` schema.

The ingestion and provisioning workflows use an administrator account separately from the application's restricted account.

### 5.3 Deterministic Business Rule Engine

The project implements a centralized rule registry and deterministic evaluation layer.

| Rule | Condition | Evaluation |
|---|---|---|
| CC-001 | High Risk and delay probability above 0.65 | Tier 2 escalation condition |
| CC-002 | Temperature above 4°C for applicable fresh perishables | Temperature breach |
| CC-003 | Relevant port congestion above 7.0 | Port congestion condition |

The rule engine preserves three possible outcomes:

- `triggered`
- `not_triggered`
- `not_evaluable`

Missing information is not treated as proof that a rule did not trigger.

For example, the dataset does not contain sufficient cargo-category and port-name information to establish the applicability of all temperature and port-specific SOP conditions.

The rule engine identifies conditions and provides decision support. It does not execute operational interventions.

### 5.4 Retrieval-Augmented Generation

The RAG pipeline uses:

- A versioned cold-chain incident SOP.
- Document loading and section-aware chunking.
- Sentence Transformers embeddings.
- A local FAISS vector index.
- Similarity-based retrieval filtering.

The retrieved SOP sections are supplied as evidence to the agent.

The vector index is a generated artifact and can be rebuilt from the source SOP document.

### 5.5 Agentic AI with LangGraph

The agent uses LangGraph to orchestrate tool execution and response generation.

Its reliability mechanisms include:

- Tool-driven operational investigation.
- Current-turn evidence isolation.
- Evidence validation.
- Bounded recovery attempts.
- Recursion limits.
- Failure-aware response generation.
- Conversation context management.
- Grounded final-response construction.

The system distinguishes between historical conversation context and evidence obtained during the current request.

### 5.6 Model Context Protocol

The MCP server exposes five controlled tools:

1. `get_telemetry_overview`
2. `get_tier2_escalation_candidates`
3. `get_temperature_review_candidates`
4. `search_cold_chain_sop`
5. `evaluate_cold_chain_rules`

The MCP client validates the expected tool set and rejects missing, unexpected, or duplicate tools during initialization.

### 5.7 FastAPI Backend

The FastAPI application provides:

- `GET /health` — health-check endpoint.
- `POST /api/v1/chat` — conversational agent endpoint.
- `GET /api/v1/dashboard` — operations dashboard data.

Additional backend capabilities include:

- Pydantic request and response validation.
- Request ID validation and generation.
- Structured request logging.
- Sanitized API error handling.
- Agent integration.
- Evidence and source metadata in responses.

### 5.8 Streamlit Frontend

The Streamlit application provides two primary interfaces:

- **Operations Overview:** historical logistics and risk analytics.
- **AI Assistant:** conversational access to the agent.

The dashboard visualizes the available dataset. It is not a live shipment-tracking service.

### 5.9 Experiment Tracking with MLflow

ColdChain-AI uses MLflow 3.18.0 for local experiment tracking.

The tracking configuration uses:

- SQLite metadata database: `mlflow.db`
- Local artifact directory: `mlartifacts/`
- Shared configuration and validation: `app/mlops/tracking.py`

Two experiments are currently tracked:

| Experiment | Purpose |
|---|---|
| `coldchain-predictive-feasibility` | Compare the mean baseline, linear regression, and ExtraTrees regression |
| `coldchain-rule-engine-regression` | Track deterministic golden-rule regression results |

The tracking layer records relevant parameters, metrics, dataset fingerprints, experiment metadata, and selected reports. It does not upload the raw dataset or trained model files to a remote tracking service.

The tracking database and artifact directory are local development data and are excluded from Git.

## 6. Guardrails and Reliability Engineering

ColdChain-AI implements application-level guardrails rather than relying on a dedicated guardrails framework.

| Control | Purpose |
|---|---|
| MCP tool allowlist | Restricts available tool capabilities |
| Restricted SQL account | Limits database access to approved views |
| SQL validation | Constrains database operations |
| Input validation | Enforces API request schemas and limits |
| Prompt-injection instructions | Establishes boundaries for untrusted input and retrieved content |
| Evidence validation | Checks required evidence before response generation |
| Current-turn isolation | Prevents historical tool results from being reused as current evidence |
| Bounded recovery | Limits repeated evidence-recovery attempts |
| Response grounding | Constrains answers to available evidence |
| Deterministic rule evaluation | Keeps business-rule outcomes independent of LLM interpretation |
| Fallback handling | Avoids presenting unsupported answers as verified facts |

These are custom application-level controls. The project does not claim to implement NVIDIA NeMo Guardrails, Guardrails AI, or Llama Guard.

## 7. Evaluation and Testing

### Automated test suite

The current automated test suite contains:

**84 passed, 0 failed** in the latest full test run.

The suite covers:

- API behavior and request validation.
- Database tool behavior and failure handling.
- MCP client and tool allowlisting.
- Evidence collection and inference.
- Evidence validation and recovery.
- Response grounding.
- Prompt-security controls.
- Deterministic rule evaluation.
- Conversation memory and current-turn isolation.
- Agent graph recursion and reliability.

The latest full test run reported four warnings: three SWIG deprecation warnings and one LangChain MCP beta warning.

### Golden rule evaluation

The deterministic rule evaluation fixture contains:

| Metric | Result |
|---|---:|
| Test cases | 30 |
| Rule evaluations | 90 |
| Expected-status agreement | 100% |

This result measures agreement with the expected outcomes in the deterministic regression fixture. It is not real-world incident prediction accuracy or independent validation of the underlying SOP.

### Machine learning feasibility decision

Exploratory experiments evaluated whether `delivery_time_deviation` could be predicted reliably using the available dataset.

The tested models did not demonstrate meaningful improvement over the baseline.

Consequently, a production ML prediction model was not deployed.

This is an intentional engineering decision: the project prioritizes deterministic, explainable operational rules over presenting an inadequately validated predictive model.

### MLflow experiment results

The predictive-feasibility experiment compares three approaches using a chronological train/test split:

| Model | MAE | RMSE | R2 |
|---|---:|---:|---:|
| Mean baseline | 3.695906 | 4.163646 | -0.000073 |
| Linear regression | 3.698446 | 4.167392 | -0.001873 |
| ExtraTrees regression | 3.713070 | 4.181086 | -0.008468 |

Neither tested model improved on the mean baseline. The MLflow run records the comparison metrics, model parameters, dataset hash, split metadata, and reports.

The rule-engine experiment tracks the golden regression benchmark:

- 30 golden cases.
- 90 rule-status evaluations across three rules.
- 100% expected-status agreement.
- Benchmark reports and metadata logged as local artifacts.

These results are reproducibility and regression evidence. They do not establish real-world predictive accuracy or operational effectiveness.

## 8. Project Setup

### 8.1 Prerequisites

A local development environment requires:

- Python 3.12.
- Git.
- Docker Desktop or an equivalent SQL Server environment.
- Microsoft SQL Server with ODBC Driver 18.
- A Groq API key.
- Access to the required dataset and SOP assets.
- A SQL Server administrator account for database provisioning.

**Important:** Some source assets are intentionally excluded from this repository because redistribution permissions have not been verified.

A fresh clone does not automatically contain the raw dataset, cleaned dataset, SOP document, FAISS index, or a provisioned SQL Server database.

### 8.2 Clone the repository

```bash
git clone https://github.com/nikhilraikar0796/ColdChain-AI.git
cd ColdChain-AI
```

### 8.3 Create the virtual environment

Windows:

```cmd
python -m venv venv
venv\Scripts\activate
```

### 8.4 Install dependencies

```cmd
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Verify:

```cmd
python -m pip check
```

### 8.5 Configure environment variables

Create a local `.env` file using `.env.example` as the template.

Configure the required values:

- `GROQ_API_KEY`
- `GROQ_MODEL`
- `GROQ_TEMPERATURE`
- `GROQ_MAX_TOKENS`
- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DB_DRIVER`
- `DB_TRUST_SERVER_CERTIFICATE`
- `EMBEDDING_MODEL`
- `VECTOR_STORE_PATH`

Use the restricted application login for runtime database access.

Never commit actual API keys or passwords.

### 8.6 Prepare the external data assets

Obtain the original dataset and SOP separately, subject to their applicable licenses and redistribution terms.

Expected local locations:

```text
data/
├── raw/
│   └── dynamic_supply_chain_logistics_dataset.csv
├── processed/
│   └── cleaned_supply_chain_data.csv
├── policy/
│   └── Cold_Chain_Incident_SOP_v2.md
└── vector_store/
```

Generate the cleaned dataset using:

```cmd
python scripts/clean_dataset.py
```

Build the SOP vector store:

```cmd
python scripts/build_sop_vector_store.py
```

The vector-store script generates the FAISS index and metadata required for SOP retrieval.

### 8.7 Prepare SQL Server

Provision a SQL Server instance and create the `ColdChainDB` database.

The repository does not currently include a Docker Compose file or an automated database-creation script. Database creation and SQL Server container provisioning must therefore be performed separately.

After the database exists, execute the following steps in order.

**Step 1 — Create the telemetry table**

Execute `scripts/create_database_schema.sql` against `ColdChainDB` using the SQL Server administrator account.

**Step 2 — Create database indexes**

Execute `scripts/create_database_indexes.sql`.

**Step 3 — Ingest the cleaned dataset**

```cmd
python scripts/ingest_to_sqlserver.py
```

This administrative ingestion script connects using the SQL Server `sa` account and prompts for its password.

**Step 4 — Create semantic views**

```cmd
python scripts/create_semantic_views.py
```

This creates the `agent_views` schema and the three application-facing SQL views.

**Step 5 — Create the restricted agent login**

```cmd
python scripts/create_agent_login.py
```

This provisions `coldchain_agent_login` and grants SELECT permission on the `agent_views` schema.

Use strong, separate passwords for administrator and application accounts.

**Step 6 — Verify database views**

```cmd
python scripts/verify_semantic_views.py
```

The verification script checks record counts and the Tier 2 view condition.

The application should use the restricted login, not the administrator account.

### 8.8 View local MLflow experiments

The MLflow tracking database and artifact store are initialized by the experiment scripts. Run the following command from the repository root to open the local MLflow UI:

```cmd
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

Open `http://127.0.0.1:5000` in your browser.

Keep the terminal running while using the UI. Stop the UI with `Ctrl+C`.

The UI reads the local tracking database. It is not a remotely hosted tracking server.

## 9. Running the Application

Start the components in separate terminal windows.

### Terminal 1 — SQL Server

Start your provisioned SQL Server environment.

For the existing local development environment, the container is named:

```cmd
docker start coldchain-sqlserver
```

### Terminal 2 — MCP server

```cmd
python -m app.mcp.server
```

### Terminal 3 — FastAPI backend

```cmd
uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

### Terminal 4 — Streamlit frontend

```cmd
streamlit run frontend/app.py --server.port 8501
```

Open the frontend at:

`http://localhost:8501`

FastAPI documentation is available at:

`http://127.0.0.1:8000/docs`

Health check:

`http://127.0.0.1:8000/health`

The MCP server must be running before the FastAPI application starts because the backend initializes its MCP tools during startup.

Optional process-level configuration:

- `COLDCHAIN_MCP_URL` — MCP server URL.
- `COLDCHAIN_API_URL` — frontend API base URL.

## 10. Configuration and Security

The project follows several security-oriented design principles:

- Keep credentials in local environment variables.
- Exclude `.env` and secrets from version control.
- Use a dedicated restricted SQL login for application access.
- Avoid granting broad database roles to the agent.
- Expose approved SQL views instead of unrestricted raw-table access.
- Validate API inputs.
- Use parameterized SQL operations.
- Validate MCP tool availability.
- Preserve explicit failure and evidence-validation states.

The current application is a local development system. It is not yet hardened for unrestricted public or enterprise deployment.

## 11. Known Limitations

The following limitations are documented and should be considered when evaluating the project.

1. **Historical data:** The initial dataset covers January 2021 through August 2024. Dashboard results are historical, not live telemetry.
2. **Missing business attributes:** Cargo category and port name are not sufficiently available in the dataset to establish applicability for all SOP rules.
3. **No production predictive model:** Exploratory ML experiments did not justify deploying a shipment-delay prediction model.
4. **Conversation persistence:** LangGraph currently uses `InMemorySaver`; conversation checkpoints are not durable across application restarts.
5. **Deployment:** The application services are not yet delivered as a complete containerized deployment.
6. **Authentication:** Production-grade API authentication and authorization remain future work.
7. **Operational monitoring:** Centralized production monitoring, alerting, and comprehensive LLM cost and latency observability remain future work.
8. **Evaluation scope:** Golden-rule tests establish deterministic regression agreement, not real-world operational accuracy.
9. **External assets:** The raw dataset and SOP must be obtained separately before the complete data and RAG workflows can be reproduced.
10. **Local experiment tracking:** MLflow currently uses a local SQLite database and filesystem artifact store. Remote tracking, centralized access, backup, and production-grade tracking infrastructure are not configured.

## 12. Development Roadmap

| Phase | Scope | Status |
|---|---|---|
| Phase 0 | Project foundation | Completed |
| Phase 1 | Data engineering | Completed |
| Phase 2 | ML feasibility analysis | Completed |
| Phase 3 | Deterministic rules and RAG foundation | Completed |
| Phase 4 | Agent development and reliability | Completed |
| Phase 5 | FastAPI backend and MCP integration | Completed |
| Phase 6 | Streamlit frontend | Completed |
| Phase 7 | Evaluation, guardrails and observability | Implemented |
| Phase 8 | Deployment and production hardening | Planned |

### Future engineering priorities

- Durable LangGraph checkpoint storage.
- Authentication, authorization, and API rate limiting.
- Containerization of application services.
- CI/CD pipeline.
- Adversarial prompt-injection testing.
- Broader RAG retrieval and grounding evaluations.
- Load, concurrency, and resilience testing.
- Centralized logs, metrics, traces, and alerting.
- Production secrets and configuration management.

## 13. Project Documentation

Additional engineering decisions and implementation details are documented in:

| Document | Description |
|---|---|
| `docs/ML_FEASIBILITY_DECISION.md` | Why no production ML prediction model was deployed |
| `docs/PHASE_3_RULE_ENGINE.md` | Deterministic business-rule implementation |
| `docs/PHASE_4_AGENT_RELIABILITY.md` | Agent reliability and evidence handling |
| `docs/PHASE_6_FRONTEND.md` | Streamlit frontend implementation |
| `docs/PHASE_7_EVALUATION_GUARDRAILS_OBSERVABILITY.md` | Evaluation, guardrails, and observability |
| `docs/MLFLOW_EXPERIMENT_TRACKING.md` | Local MLflow setup, experiment inventory, tracked outputs, and limitations |

## 14. Engineering Philosophy

ColdChain-AI is built around the principle that an AI system should not produce operational conclusions without adequate evidence.

The design deliberately separates:

- Deterministic business logic from probabilistic LLM generation.
- Database access from agent reasoning.
- SOP retrieval from policy interpretation.
- Evidence collection from final response generation.
- Verified results from incomplete or unavailable information.

The project also treats unsuccessful ML experiments as valid engineering outcomes. A model should not be deployed merely because a machine-learning component is expected in an AI portfolio project.

The goal is to build a system that is explainable, testable, controlled, and progressively closer to production-grade engineering standards.

## 15. License and Data Usage

The repository's code license and the licenses of external datasets, documents, and model assets must be considered separately.

The original dataset and SOP are excluded from version control pending redistribution-permission verification.

Users reproducing the project must obtain the required external assets lawfully and comply with their respective terms.

---

**ColdChain-AI — Evidence-grounded intelligence for cold-chain logistics operations.**