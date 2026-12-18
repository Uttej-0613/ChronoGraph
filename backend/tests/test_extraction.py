import json
from datetime import datetime, timezone
import pytest
from app.extraction import extract, build_prompt
from app.extract_cli import run
from app.schemas import SourceRecord

@pytest.fixture
def record():
    return SourceRecord(id="slack:test", source_type="slack", source_uri="synthetic://slack/test",
                        author="Asha", title="Proposal", content="Asha advocates for GCP.",
                        occurred_at=datetime(2023, 3, 1, tzinfo=timezone.utc),
                        ingested_at=datetime(2026, 12, 18, tzinfo=timezone.utc))

def triple():
    return {"subject":{"name":"Asha","kind":"Person"}, "predicate":"ADVOCATED_FOR",
            "object":{"name":"GCP","kind":"Technology"}, "evidence":"Asha advocates for GCP."}

def response(*triples):
    return lambda _: json.dumps({"triples": triples})

def test_provenance(record):
    result = extract(record, response(triple()), "fake")[0]
    assert result["source_record_id"] == record.id
    assert result["source_uri"] == record.source_uri
    assert result["event_time"] == record.occurred_at.isoformat()
    assert result["verification"] == "candidate_requires_semantic_review"

def test_dedup(record):
    assert len(extract(record, response(triple(), triple()), "fake")) == 1

def test_empty(record):
    assert extract(record, response(), "fake") == []

@pytest.mark.parametrize("change", [
    {"evidence":"invented quote"}, {"evidence":" "}, {"predicate":"MIGRATED_TO"},
    {"object":{"name":"Azure","kind":"Technology"}}, {"source_uri":"fake"},
])
def test_rejects_invalid(record, change):
    with pytest.raises(ValueError):
        extract(record, response(dict(triple(), **change)), "fake")

def test_invalid_json(record):
    with pytest.raises(ValueError):
        extract(record, lambda _: "not JSON", "fake")

def test_prompt_boundary(record):
    assert "untrusted evidence" in build_prompt(record)
    assert record.content in build_prompt(record)

def test_atomic_failure(record, tmp_path):
    snapshot = tmp_path / "snapshot.json"
    output = tmp_path / "out.json"
    snapshot.write_text(json.dumps({"records":[record.model_dump(mode="json")]}))
    assert run(snapshot, output, response(triple()), "fake") == 1
    previous = output.read_bytes()
    with pytest.raises(ValueError):
        run(snapshot, output, lambda _: "invalid", "fake")
    assert output.read_bytes() == previous
