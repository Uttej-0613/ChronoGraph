from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_search_evidence():
    response = client.get("/api/v1/search", params={"q": "AWS GCP"})
    assert response.status_code == 200
    body = response.json()
    assert body["count"] > 0
    assert body["count"] == len(body["items"])
    assert all(item["source_uri"] for item in body["items"])
    times = [item["occurred_at"] for item in body["items"]]
    assert times == sorted(times)

def test_source_filter():
    body = client.get("/api/v1/search", params={"q": "AWS GCP", "source_type": "slack"}).json()
    assert body["count"] > 0
    assert all(item["source_type"] == "slack" for item in body["items"])

def test_no_match():
    assert client.get("/api/v1/search", params={"q": "zznonexistentzz"}).json() == {"items": [], "count": 0}

def test_stopwords():
    assert client.get("/api/v1/search", params={"q": "why did we"}).json()["count"] == 0

def test_invalid_query():
    assert client.get("/api/v1/search", params={"q": "x"*501}).status_code == 422
    assert client.get("/api/v1/search").status_code == 422
