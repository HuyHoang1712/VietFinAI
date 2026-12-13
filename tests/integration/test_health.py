import json

from fastapi.testclient import TestClient

from vietfin_ai.api.app import create_app


def test_health_and_request_logging(tmp_path, monkeypatch, capsys):
    database = tmp_path / "demo.sqlite3"
    monkeypatch.setenv("VIETFIN_DATABASE_PATH", str(database))
    monkeypatch.setenv("VIETFIN_LOG_LEVEL", "INFO")
    with TestClient(create_app()) as client:
        response = client.get("/health?example=private")
    assert database.exists()
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    output = capsys.readouterr().err
    assert "private" not in output
    event = json.loads(output)
    assert event["request_id"] == response.headers["X-Request-ID"]
    assert event["status"] == 200
    assert event["duration_ms"] >= 0
