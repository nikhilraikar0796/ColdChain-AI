# ColdChain-AI

\*\*AI-Powered Cold Chain Logistics Monitoring and Decision Support System\*\*

## 1. Project Overview

ColdChain-AI is an end-to-end engineering project designed to improve cold-chain logistics operations through data engineering, machine learning, retrieval-augmented generation (RAG), and AI agents.

The system aims to help logistics teams monitor shipments, identify potential delays, detect temperature anomalies, assess operational risks, and retrieve relevant standard operating procedures (SOPs).

This project is being developed independently, using an existing cold-chain logistics project as a business and feature reference.

## 2. Project Objectives

- Analyse and validate shipment and IoT data.

- Predict shipment delays and operational risks.

- Detect cold-chain temperature violations.

- Retrieve relevant operational policies using RAG.

- Build an AI agent for logistics decision support.

- Provide APIs and an interactive monitoring dashboard.

- Evaluate model and agent performance.

## 3. Technology Stack

| Component | Technology |

|---|---|

| Programming language | Python 3.12 |

| Data processing | Pandas, NumPy |

| Database | Microsoft SQL Server |

| Machine learning | Scikit-learn |

| LLM provider | Groq |

| Agent framework | LangGraph |

| Embeddings | Sentence Transformers |

| Vector database | FAISS |

| Backend | FastAPI |

| Frontend | Streamlit |

| MCP integration | MCP Server and Client |

| Experiment tracking | MLflow |

| Containerization | Docker |

| Version control | Git and GitHub |

## 4. Project Roadmap

- Phase 0: Project Foundation - Completed
- Phase 1: Data Engineering - Completed
- Phase 2: Machine Learning - Completed
- Phase 3: Retrieval-Augmented Generation - Completed
- Phase 4: AI Agent Development - Completed
- Phase 5: FastAPI Backend - Completed
- Phase 5.5: MCP Server and Client Integration - Planned
- Phase 6: Streamlit Frontend - Planned
- Phase 7: Evaluation, Guardrails and Observability - Planned
- Phase 8: Docker, Kubernetes and Azure Deployment - Planned

## 5. Project Structure

ColdChain-AI/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   └── main.py
│   ├── core/
│   ├── db/
│   ├── ml/
│   ├── rag/
│   ├── agents/
│   └── schemas/
├── data/
│   ├── raw/
│   ├── processed/
│   └── policy/
├── models/
├── tests/
├── logs/
├── scripts/
├── frontend/
├── docs/
├── requirements.txt
├── requirements-dev.txt
├── requirements-lock.txt
├── .env.example
├── .gitignore
└── README.md

## 6. Initial Setup

### Create and activate the virtual environment



```cmd

python -m venv venv

venv\\Scripts\\activate

```

### Install dependencies

```cmd

python -m pip install -r requirements.txt

```

### Verify dependencies


```cmd

python -m pip check

```

### Configure environment variables

Create a local `.env` file using `.env.example` as a reference. Add actual credentials only when the corresponding integration is implemented.



## 7. Data Sources

The initial project dataset is a supply-chain logistics CSV file, accompanied by a cold-chain incident SOP.
Data validation, business-rule verification, and data licensing checks will be performed before production use or public redistribution.

## 8. Security Principles

- Keep API keys and passwords in local environment variables.

- Never commit `.env` to Git.

- Use parameterized SQL queries.

- Apply appropriate database permissions.

- Validate incoming API requests.

- Avoid exposing sensitive shipment information.

## 10. Development Status

**Current status:** Phase 5 - FastAPI Backend completed.

Implemented:
- Versioned FastAPI chat endpoint (`/api/v1/chat`).
- Health-check endpoint (`/health`).
- Pydantic request and response validation.
- LangGraph agent integration.
- Conversation ID generation and reuse.
- Structured SQL, SOP and deterministic rule evidence responses.
- Sanitized API error handling.

**Testing:**
- Automated pytest suite: 27 passed.
- Existing agent regression suite: all 37 test scripts passed.
- Dependency validation: no broken requirements.

**Next phase:** Phase 5.5 - MCP Server and Client Integration.

**Current limitation:** Conversation checkpoints use LangGraph `InMemorySaver`; they are not persisted across application restarts. Durable checkpoint storage and production authentication remain future improvements.

This README will be updated as the project develops.
s