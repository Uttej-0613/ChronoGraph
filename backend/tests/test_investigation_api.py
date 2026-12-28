from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.query_router import QueryType
from app.temporal_queries import TemporalEvent, TemporalQueryResult
from app.investigation_paths import InvestigationPath, InvestigationPath, InvestigationResult, InvestigationStep

client = TestClient(app)
ENTITY = "entity:" + "a" * 64


def test_lexical_investigation_returns_original_source_evidence():
    response = client.post("/api/v1/investigations", json={
        "question": "Find database migration discussion",
        "limit": 10,
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["query_type"] == QueryType.EVIDENCE_SEARCH.value
    assert payload["claims"] == []
    assert payload["result"]["count"] > 0
    assert payload["evidence"]
    assert payload["evidence"][0]["source_record_id"]
    assert payload["evidence"][0]["source_uri"]
    assert payload["evidence"][0]["quote"]
    assert payload["coverage_gaps"] == []


def test_temporal_route_calls_bounded_temporal_service():
    event = TemporalEvent(
        id="relation:" + "b" * 64,
        timestamp="2023-04-12T04:30:00Z",
        predicate="ADVOCATED_FOR",
        subject={"id": ENTITY, "name": "Engineer"},
        object={"id": "entity:" + "c" * 64, "name": "GCP"},
        evidence="Engineer supports GCP.",
        source={"id": "slack:1", "source_uri": "https://example.org/1"},
        verification="candidate_requires_semantic_review",
    )
    result = TemporalQueryResult((event,), 10, False)
    with patch("app.investigation_api.GraphSettings.from_env"), patch(
        "app.investigation_api.query_temporal_events", return_value=result
    ) as retrieve:
        response = client.post("/api/v1/investigations", json={
            "question": "Show the timeline of decisions",
            "entity_id": ENTITY,
            "start_at": "2023-04-01T00:00:00Z",
            "end_at": "2023-05-01T00:00:00Z",
            "limit": 10,
        })
    assert response.status_code == 200
    assert response.json()["query_type"] == "temporal_events"
    assert response.json()["result"]["count"] == 1
    assert response.json()["evidence"][0]["source_record_id"] == "slack:1"
    retrieve.assert_called_once()


def test_path_route_requires_entity_id_and_calls_path_service():
    missing = client.post("/api/v1/investigations", json={
        "question": "Show the investigation path between decisions"
    })
    assert missing.status_code == 422

    path = InvestigationPath(
        start_entity={"id": ENTITY, "name": "Engineer"},
        end_entity={"id": "entity:" + "c" * 64, "name": "GCP"},
        steps=(InvestigationStep(
            relationship_id="relation:" + "d" * 64,
            predicate="ADVOCATED_FOR",
            timestamp="2023-04-12T04:30:00Z",
            subject={"id": ENTITY, "name": "Engineer"},
            object={"id": "entity:" + "c" * 64, "name": "GCP"},
            evidence="Engineer supports GCP.",
            source={"id": "slack:1", "source_uri": "https://example.org/1"},
            verification="candidate_requires_semantic_review",
        ),),
        first_event_at="2023-04-12T04:30:00Z",
        last_event_at="2023-04-12T04:30:00Z",
    )
    with patch("app.investigation_api.GraphSettings.from_env"), patch(
        "app.investigation_api.find_investigation_paths",
        return_value=InvestigationResult((path,), 10, False),
    ) as retrieve:
        response = client.post("/api/v1/investigations", json={
            "question": "Show the investigation path",
            "entity_id": ENTITY,
            "max_depth": 2,
            "limit": 10,
        })
    assert response.status_code == 200
    payload = response.json()
    assert payload["query_type"] == "investigation_paths"
    assert payload["result"]["count"] == 1
    assert payload["evidence"][0]["quote"] == "Engineer supports GCP."
    retrieve.assert_called_once()


def test_rejects_invalid_request_bounds_and_extra_fields():
    invalid_payloads = [
        {"question": ""},
        {"question": "x" * 501},
        {"question": "valid", "limit": 0},
        {"question": "valid", "limit": 101},
        {"question": "valid", "max_depth": 6},
        {"question": "valid", "entity_id": "Person:1"},
        {"question": "valid", "unexpected": "value"},
        {"question": "timeline", "start_at": "2023-01-01T00:00:00"},
        {"question": "timeline", "start_at": "2023-02-01T00:00:00Z",
         "end_at": "2023-01-01T00:00:00Z"},
    ]
    for payload in invalid_payloads:
        response = client.post("/api/v1/investigations", json=payload)
        assert response.status_code == 422, (payload, response.text)


def test_graph_configuration_failure_is_reported_as_service_unavailable():
    with patch("app.investigation_api.GraphSettings.from_env",
               side_effect=__import__("app.graph_connection", fromlist=["GraphConfigurationError"]).GraphConfigurationError("missing")):
        response = client.post("/api/v1/investigations", json={
            "question": "Show the timeline of decisions"
        })
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
