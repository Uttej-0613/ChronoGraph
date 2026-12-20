from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_date_bound_and_provenance():
    response = client.get("/api/v1/timeline", params={"q": "GCP", "end": "2023-03-31T23:59:59Z"})
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert all(r["occurred_at"][:7] == "2023-03" for r in body["items"])
    assert len(body["edges"]) == body["count"]
    assert all(e["source_uri"].startswith("synthetic://") for e in body["edges"])
    assert all(e["kind"] == "AUTHORED" for e in body["edges"])

def test_expansion_is_explicit_and_bounded():
    params = {"q": "GCP", "author": "ravi menon", "expand_authors": "true", "limit": 2}
    body = client.get("/api/v1/timeline", params=params).json()
    assert body["count"] == 2
    events = [n for n in body["nodes"] if n["kind"] == "evidence"]
    assert {n["selection"] for n in events} == {"direct_match", "same_author_label"}
    assert all(r["author"] == "Ravi Menon" for r in body["items"])

def test_expansion_does_not_cross_date_boundary():
    body = client.get("/api/v1/timeline", params={"q": "GCP", "author": "Ravi Menon",
        "end": "2023-03-31T23:59:59Z", "expand_authors": "true"}).json()
    assert body["count"] == 1

def test_invalid_bounds_and_no_match():
    assert client.get("/api/v1/timeline", params={"q":"GCP", "start": "2023-05-01T00:00:00Z",
        "end": "2023-01-01T00:00:00Z"}).status_code == 422
    assert client.get("/api/v1/timeline", params={"q":"GCP", "start": "2023-01-01T00:00:00"}).status_code == 422
    assert client.get("/api/v1/timeline", params={"q":"nonexistentzz", "expand_authors": "true"}).json()["count"] == 0

def test_source_filter():
    body = client.get("/api/v1/timeline", params={"q":"GCP", "source_type":"github"}).json()
    assert body["count"] == 1
    assert body["items"][0]["source_type"] == "github"

def test_limit_prefers_relevance_before_chronological_order():
    from app.storage import load_records
    from app.timeline import timeline
    # Exact overlap on both words should beat earlier records matching only GCP.
    result = timeline(load_records(), "GCP pilot", limit=1)
    assert result["items"][0].id == "github:pr:42"
