
import pytest
from fastapi.testclient import TestClient
import app.api.main as main_module
from app.api.main import app
import app.api.routes.chat as chat_route
import app.api.routes.dashboard as dashboard_route


client = TestClient(app)


def mock_agent_result():
    """Return a representative successful LangGraph response."""
    return {
        "answer": "Cold-chain monitoring response.",
        "sql_results": [],
        "sop_results": [],
        "rule_results": [],
        "sources": ["Cold Chain SOP"],
        "errors": [],
        "evidence_validation_status": "complete",
        "response_validation_status": "passed",
        "response_used_fallback": False,
        "response_validation_issues": [],
    }


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "ColdChain-AI"


def test_chat_success_and_generated_conversation_id(monkeypatch):
    def fake_invoke(state, thread_id=None):
        assert state["question"] == "Explain cold-chain monitoring."
        assert thread_id.startswith("coldchain-")
        return mock_agent_result()

    monkeypatch.setattr(
        chat_route,
        "invoke_agent_graph",
        fake_invoke,
    )

    response = client.post(
        "/api/v1/chat",
        json={"message": "Explain cold-chain monitoring."},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["conversation_id"].startswith("coldchain-")
    assert data["answer"] == "Cold-chain monitoring response."
    assert data["sources"] == ["Cold Chain SOP"]
    assert data["evidence_validation_status"] == "complete"
    assert data["response_validation_status"] == "passed"
    assert data["response_used_fallback"] is False


def test_chat_reuses_existing_conversation_id(monkeypatch):
    existing_id = "coldchain-test-conversation"
    captured = {}

    def fake_invoke(state, thread_id=None):
        captured["thread_id"] = thread_id
        captured["question"] = state["question"]
        return mock_agent_result()

    monkeypatch.setattr(
        chat_route,
        "invoke_agent_graph",
        fake_invoke,
    )

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "What happens when temperature exceeds 4C?",
            "conversation_id": existing_id,
        },
    )

    assert response.status_code == 200
    assert response.json()["conversation_id"] == existing_id
    assert captured["thread_id"] == existing_id
    assert captured["question"] == (
        "What happens when temperature exceeds 4C?"
    )


def test_chat_sanitizes_internal_agent_failure(monkeypatch, caplog):
    def failing_invoke(*args, **kwargs):
        raise RuntimeError("controlled test failure")

    monkeypatch.setattr(
        chat_route,
        "invoke_agent_graph",
        failing_invoke,
    )

    response = client.post(
        "/api/v1/chat",
        json={"message": "Trigger controlled failure"},
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "The ColdChain-AI agent could not process the request."
    }

    assert "controlled test failure" not in response.text
    assert "controlled test failure" in caplog.text


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "   "},
        {"message": "A" * 4001},
        {"message": "Valid message", "unexpected_field": "rejected"},
        {"message": "Valid message", "conversation_id": "C" * 129},
    ],
)
def test_invalid_chat_requests(payload):
    response = client.post(
        "/api/v1/chat",
        json=payload,
    )

    assert response.status_code == 422

def test_mcp_lifespan_initializes_agent_graph(monkeypatch):
    calls = {}

    async def fake_load_mcp_tools():
        calls["loaded"] = True
        return ["mock-mcp-tool"]

    def fake_initialize_mcp_agent_graph(tools):
        calls["tools"] = tools

    monkeypatch.setattr(
        main_module,
        "load_mcp_tools",
        fake_load_mcp_tools,
    )

    monkeypatch.setattr(
        main_module,
        "initialize_mcp_agent_graph",
        fake_initialize_mcp_agent_graph,
    )

    with TestClient(main_module.app) as lifespan_client:
        response = lifespan_client.get("/health")

    assert response.status_code == 200
    assert calls["loaded"] is True
    assert calls["tools"] == ["mock-mcp-tool"]


def test_dashboard_metrics_success(monkeypatch):
    class FakeCursor:
        def __init__(self):
            self.description = None
            self.query_count = 0
            self.closed = False

        def execute(self, query):
            self.query_count += 1

            if self.query_count == 1:
                self.description = None
            elif self.query_count == 2:
                self.description = None
            else:
                self.description = [
                    ("telemetry_id",),
                    ("recorded_at",),
                    ("latitude",),
                    ("longitude",),
                    ("iot_temperature",),
                    ("risk_classification",),
                    ("delay_probability",),
                    ("eta_variation_hours",),
                    ("traffic_congestion_level",),
                    ("port_congestion_level",),
                    ("disruption_likelihood_score",),
                ]

        def fetchone(self):
            return (
                32065,
                8674,
                21817,
                0.044791,
                0.699076,
                "2021-01-01T00:00:00",
                "2024-08-29T00:00:00",
            )

        def fetchall(self):
            if self.query_count == 2:
                return [
                    ("High Risk", 23944),
                    ("Low Risk", 3110),
                    ("Moderate Risk", 5011),
                ]

            return [
                (
                    32065,
                    "2024-08-29T00:00:00",
                    40.3,
                    -77.0,
                    3.5,
                    "High Risk",
                    0.8,
                    1.2,
                    5.0,
                    4.0,
                    0.9,
                )
            ]

        def close(self):
            self.closed = True

    class FakeConnection:
        def __init__(self):
            self.fake_cursor = FakeCursor()
            self.closed = False

        def cursor(self):
            return self.fake_cursor

        def close(self):
            self.closed = True

    fake_connection = FakeConnection()

    monkeypatch.setattr(
        dashboard_route,
        "get_db_connection",
        lambda: fake_connection,
    )

    response = client.get("/api/v1/dashboard")

    assert response.status_code == 200

    data = response.json()

    assert data["summary"]["total_records"] == 32065
    assert data["summary"]["temperature_above_4c"] == 8674
    assert data["summary"]["temperature_below_0c"] == 21817
    assert len(data["risk_distribution"]) == 3
    assert data["risk_distribution"][0]["risk_classification"] == "High Risk"
    assert data["risk_distribution"][0]["record_count"] == 23944
    assert len(data["recent_records"]) == 1
    assert data["recent_records_limit"] == 20

    assert fake_connection.closed is True
    assert fake_connection.fake_cursor.closed is True


def test_dashboard_database_failure_is_sanitized(monkeypatch, caplog):
    def failing_connection():
        raise RuntimeError("controlled database failure")

    monkeypatch.setattr(
        dashboard_route,
        "get_db_connection",
        failing_connection,
    )

    response = client.get("/api/v1/dashboard")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Dashboard metrics are temporarily unavailable."
    }

    assert "controlled database failure" not in response.text
    assert "controlled database failure" in caplog.text