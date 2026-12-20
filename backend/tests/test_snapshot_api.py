import json
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.pipeline import ROOT, run_pipeline
from app.storage import load_snapshot
import pytest
client = TestClient(app)

def test_pipeline_snapshot_drives_all_evidence_endpoints(tmp_path, monkeypatch):
    path = run_pipeline(ROOT / "data" / "exports", tmp_path, datetime(2026,12,20,tzinfo=timezone.utc))
    monkeypatch.setenv("CHRONOGRAPH_SNAPSHOT_PATH", str(path))
    records = load_snapshot(path)
    assert len(records) == 4
    assert client.get("/api/v1/records").json()["count"] == 4
    identifier = records[0].id
    assert client.get("/api/v1/records/"+identifier).json()["id"] == identifier
    assert client.get("/api/v1/search", params={"q":"migration"}).status_code == 200
    assert client.get("/api/v1/timeline", params={"q":"migration"}).status_code == 200

def test_invalid_snapshot_fails_closed_and_hides_path(tmp_path, monkeypatch):
    path = tmp_path / "secret-path.json"
    path.write_text("broken")
    monkeypatch.setenv("CHRONOGRAPH_SNAPSHOT_PATH", str(path))
    response = client.get("/api/v1/records")
    assert response.status_code == 503
    assert "secret-path" not in response.text
    assert client.get("/api/v1/timeline", params={"q":"GCP"}).status_code == 503

def test_atomic_update_visible_without_restart(tmp_path, monkeypatch):
    from app.pipeline import atomic_json
    path = run_pipeline(ROOT / "data" / "exports", tmp_path)
    monkeypatch.setenv("CHRONOGRAPH_SNAPSHOT_PATH", str(path))
    assert client.get("/api/v1/records").json()["count"] == 4
    body = json.loads(path.read_text())
    removed = body["records"].pop()
    body["counts"][removed["source_type"]] -= 1
    atomic_json(path, body)
    assert client.get("/api/v1/records").json()["count"] == 3

def test_count_mismatch_and_size_limit(tmp_path, monkeypatch):
    path = run_pipeline(ROOT / "data" / "exports", tmp_path)
    body = json.loads(path.read_text())
    body["counts"]["slack"] += 1
    path.write_text(json.dumps(body))
    with pytest.raises(ValueError, match="count mismatch"):
        load_snapshot(path)
    monkeypatch.setattr("app.storage.MAX_SNAPSHOT_BYTES", 8)
    with pytest.raises(ValueError, match="exceeds"):
        load_snapshot(path)
