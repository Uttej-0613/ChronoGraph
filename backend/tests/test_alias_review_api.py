import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def review_client(tmp_path, monkeypatch):
    monkeypatch.setenv("CHRONOGRAPH_REVIEW_API_KEY", "test-secret-key")
    monkeypatch.setenv(
        "CHRONOGRAPH_ALIAS_DB_PATH", str(tmp_path / "alias-reviews.sqlite3")
    )
    return TestClient(app)


def headers(key="test-secret-key", reviewer="reviewer-test"):
    return {"X-Review-API-Key": key, "X-Reviewer-ID": reviewer}


def proposal_payload():
    return {
        "alias": "GCP",
        "canonical_name": "Google Cloud Platform",
        "kind": "Technology",
        "source_record_ids": ["slack:123", "github:456"],
    }


def test_alias_review_routes_reject_missing_or_invalid_api_key(review_client):
    assert review_client.get("/api/v1/alias-reviews").status_code == 401
    assert review_client.get(
        "/api/v1/alias-reviews", headers=headers(key="wrong")
    ).status_code == 401


def test_alias_review_api_creates_lists_decides_and_audits(review_client):
    created = review_client.post(
        "/api/v1/alias-reviews", json=proposal_payload(), headers=headers()
    )
    assert created.status_code == 201
    proposal_id = created.json()["proposal_id"]

    listed = review_client.get("/api/v1/alias-reviews?status=pending", headers=headers())
    assert listed.status_code == 200
    assert listed.json()["count"] == 1
    assert listed.json()["items"][0]["alias"] == "GCP"

    decision = review_client.post(
        f"/api/v1/alias-reviews/{proposal_id}/decision",
        json={"status": "approved", "note": "Evidence confirms the alias."},
        headers=headers(reviewer="reviewer-17"),
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"

    audit = review_client.get(
        f"/api/v1/alias-reviews/{proposal_id}/audit", headers=headers()
    )
    assert audit.status_code == 200
    assert audit.json()["count"] == 1
    assert audit.json()["events"][0]["reviewer"] == "reviewer-17"


def test_alias_review_api_rejects_invalid_and_duplicate_decisions(review_client):
    created = review_client.post(
        "/api/v1/alias-reviews", json=proposal_payload(), headers=headers()
    )
    proposal_id = created.json()["proposal_id"]
    invalid = review_client.post(
        f"/api/v1/alias-reviews/{proposal_id}/decision",
        json={"status": "pending"},
        headers=headers(),
    )
    assert invalid.status_code == 422

    approved = review_client.post(
        f"/api/v1/alias-reviews/{proposal_id}/decision",
        json={"status": "approved"},
        headers=headers(),
    )
    assert approved.status_code == 200
    duplicate = review_client.post(
        f"/api/v1/alias-reviews/{proposal_id}/decision",
        json={"status": "rejected"},
        headers=headers(),
    )
    assert duplicate.status_code == 409


def test_alias_review_api_returns_not_found_for_unknown_proposal(review_client):
    response = review_client.post(
        "/api/v1/alias-reviews/missing/decision",
        json={"status": "approved"},
        headers=headers(),
    )
    assert response.status_code == 404


def test_alias_review_api_fails_closed_when_key_is_not_configured(
    review_client, monkeypatch
):
    monkeypatch.delenv("CHRONOGRAPH_REVIEW_API_KEY")
    response = review_client.get(
        "/api/v1/alias-reviews", headers={"X-Reviewer-ID": "reviewer-test"}
    )
    assert response.status_code == 503


def test_alias_review_api_rejects_extra_request_fields(review_client):
    payload = {**proposal_payload(), "unexpected": "not-allowed"}
    response = review_client.post(
        "/api/v1/alias-reviews", json=payload, headers=headers()
    )
    assert response.status_code == 422
