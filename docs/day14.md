# Day 14 — Investigation API orchestration

Day 14 connects the Day 13 deterministic query router to the existing
retrieval services through a single FastAPI endpoint.

## Endpoint

`POST /api/v1/investigations`

Example request:

```json
{
  "question": "Show the timeline of architecture decisions",
  "start_at": "2023-04-01T00:00:00Z",
  "end_at": "2023-05-01T00:00:00Z",
  "source_type": "slack",
  "limit": 25
}
```

Path investigations additionally require a stable entity ID:

```json
{
  "question": "Show the investigation path",
  "entity_id": "entity:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "max_depth": 3,
  "limit": 25
}
```

## Routing and execution

- `evidence_search`: searches the existing offline source-record fixture store.
- `temporal_events`: calls the bounded, read-only Neo4j temporal query service.
- `investigation_paths`: calls the bounded, read-only multi-hop path service.
- Query and filter values are validated; caller-provided Cypher is never accepted.
- Date windows are timezone-aware, UTC-normalized by the graph services, and
  use inclusive start / exclusive end semantics.
- Source evidence is returned with stable evidence IDs, original source-record
  IDs, source URIs, exact quotes and verification status.
- Graph configuration/connectivity failures return a generic 503 response;
  secrets and raw driver errors are not returned to clients.

## Deliberate limitations

This API returns structured retrieval results and evidence references, not
LLM-generated narrative claims. `claims` remains empty until a separately
evaluated answer-synthesis component is integrated. The lexical route reads
the repository's local fixture store; live connector ingestion is not implied.
No authorization or tenant isolation is added in this milestone.

## Tests

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_investigation_api.py -q
.\.venv\Scripts\python.exe -m pytest -q
```

Tests mock the graph boundary, so they do not require a running Neo4j instance.
