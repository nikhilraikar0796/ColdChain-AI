
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.main import app


client = TestClient(app)


def test_request_id_is_generated_when_missing():
    response = client.get("/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers

    request_id = response.headers["X-Request-ID"]
    assert str(UUID(request_id)) == request_id


def test_valid_incoming_request_id_is_preserved():
    request_id = "12345678-1234-5678-1234-567812345678"

    response = client.get(
        "/health",
        headers={"X-Request-ID": request_id},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id


def test_invalid_incoming_request_id_is_replaced():
    response = client.get(
        "/health",
        headers={"X-Request-ID": "invalid-request-id"},
    )

    assert response.status_code == 200

    generated_id = response.headers["X-Request-ID"]
    assert str(UUID(generated_id)) == generated_id
    assert generated_id != "invalid-request-id"


def test_request_completion_is_logged(caplog):
    with caplog.at_level("INFO"):
        response = client.get("/health")

    assert response.status_code == 200

    records = [
        record
        for record in caplog.records
        if record.message == "HTTP request completed"
    ]

    assert records

    record = records[-1]
    assert record.request_id == response.headers["X-Request-ID"]
    assert record.http_method == "GET"
    assert record.http_path == "/health"
    assert record.http_status_code == 200
    assert record.duration_ms >= 0
