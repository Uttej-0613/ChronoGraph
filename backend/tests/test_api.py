from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "chronograph-api"}


def test_list_records_chronological_and_cited() -> None:
    response = client.get("/api/v1/records")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 5
    assert {item["source_type"] for item in payload["items"]} == {"slack", "github", "jira"}
    assert all(item["source_uri"] for item in payload["items"])
    timestamps = [item["occurred_at"] for item in payload["items"]]
    assert timestamps == sorted(timestamps)


def test_source_filter_and_limit() -> None:
    response = client.get("/api/v1/records", params={"source_type": "slack", "limit": 1})
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["source_type"] == "slack"


def test_limit_validation() -> None:
    assert client.get("/api/v1/records?limit=0").status_code == 422
    assert client.get("/api/v1/records?limit=101").status_code == 422
    assert client.get("/api/v1/records?source_type=unknown").status_code == 422


def test_get_existing_record() -> None:
    response = client.get("/api/v1/records/slack:architecture:001")
    assert response.status_code == 200
    assert response.json()["id"] == "slack:architecture:001"


def test_missing_record() -> None:
    assert client.get("/api/v1/records/not-real").status_code == 404
