
import pytest

import app.db.tools as db_tools


class FakeCursor:
    description = [("telemetry_id",), ("risk_classification",)]

    def __init__(self, rows=None, fail=False):
        self.rows = rows or []
        self.fail = fail
        self.closed = False
        self.executed = False

    def execute(self, query, limit):
        self.executed = True

        if self.fail:
            raise RuntimeError("controlled SQL failure")

        assert limit == 10

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def close(self):
        self.closed = True


def test_sql_retrieval_logs_record_count(monkeypatch, caplog):
    cursor = FakeCursor(
        rows=[
            (101, "High Risk"),
            (102, "Low Risk"),
        ]
    )
    connection = FakeConnection(cursor)

    monkeypatch.setattr(
        db_tools,
        "get_db_connection",
        lambda: connection,
    )

    with caplog.at_level("INFO"):
        records = db_tools._fetch_view_records(
            "SELECT test",
            10,
        )

    assert len(records) == 2
    assert records[0]["telemetry_id"] == 101

    logs = [
        record
        for record in caplog.records
        if record.message == "SQL view retrieval completed"
    ]

    assert logs
    assert logs[-1].record_count == 2
    assert logs[-1].requested_limit == 10
    assert logs[-1].duration_ms >= 0

    assert cursor.closed is True
    assert connection.closed is True


def test_sql_retrieval_logs_failure_and_closes_resources(
    monkeypatch,
    caplog,
):
    cursor = FakeCursor(fail=True)
    connection = FakeConnection(cursor)

    monkeypatch.setattr(
        db_tools,
        "get_db_connection",
        lambda: connection,
    )

    with caplog.at_level("ERROR"):
        with pytest.raises(RuntimeError, match="controlled SQL failure"):
            db_tools._fetch_view_records("SELECT test", 10)

    assert "SQL view retrieval failed" in caplog.text
    assert cursor.closed is True
    assert connection.closed is True


def test_sql_retrieval_rejects_invalid_limit():
    with pytest.raises(ValueError):
        db_tools._fetch_view_records("SELECT test", 0)

    with pytest.raises(ValueError):
        db_tools._fetch_view_records("SELECT test", True)


def test_sql_retrieval_handles_empty_results(monkeypatch, caplog):
    cursor = FakeCursor(rows=[])
    connection = FakeConnection(cursor)

    monkeypatch.setattr(
        db_tools,
        "get_db_connection",
        lambda: connection,
    )

    with caplog.at_level("INFO"):
        records = db_tools._fetch_view_records(
            "SELECT test",
            10,
        )

    assert records == []

    logs = [
        record
        for record in caplog.records
        if record.message == "SQL view retrieval completed"
    ]

    assert logs[-1].record_count == 0
