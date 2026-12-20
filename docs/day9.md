# Temporal evidence milestone (Day 9)
The new /api/v1/timeline endpoint returns bounded chronological source records and an evidence graph. Start the API per README and request:
```
GET /api/v1/timeline?q=GCP&end=2023-03-31T23%3A59%3A59Z&expand_authors=true
```
Time bounds are inclusive and must include a timezone. Author and source filters apply to both direct and expanded evidence. Expansion is opt-in, limited to records sharing a recorded author label, and never equates labels with unique people. Citation source URIs and event IDs remain attached. The endpoint is deterministic and operates on the existing sample fixture or an explicitly configured validated ingestion snapshot, not a live Neo4j database; no LLM or API key is required. It does not assert a migration happened or infer motives.

Next milestone: persist provenance-bearing candidate edges in Neo4j, require semantic review, and benchmark temporal retrieval versus the lexical baseline. Do not expose generated Cypher directly.

## Connect ingestion to retrieval
From backend, run `python -m app.pipeline` to publish the sample offline snapshot. Set the operator-only environment variable to its absolute path, then start the API:
```powershell
$env:CHRONOGRAPH_SNAPSHOT_PATH = (Resolve-Path ../artifacts/offline/snapshot.json).Path
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
The evidence endpoints use the validated snapshot on every call. A missing, invalid, duplicate or oversized snapshot returns 503 rather than silently falling back to synthetic records. Unset the variable to return to the original fixture. Keep a real enterprise snapshot private and bind to loopback: the prototype does not implement multi-user access control. No graph persistence is claimed.

## Optional Neo4j provenance graph publication (driver integration)
A separate CLI previews a validated snapshot without connecting to a database. With `--write` it uses one managed transaction and constant parameterized Cypher to MERGE source records with their recorded author labels under a deterministic snapshot ID. This is a source-evidence graph, not semantic candidate promotion. Use a dedicated authorized local Neo4j database, one publisher and the following constraints (run once as an operator before importing):
```cypher
CREATE CONSTRAINT chrono_evidence_key IF NOT EXISTS FOR (e:ChronoEvidence) REQUIRE (e.snapshot_id, e.id) IS UNIQUE;
CREATE CONSTRAINT chrono_author_key IF NOT EXISTS FOR (a:ChronoAuthorLabel) REQUIRE (a.snapshot_id, a.label) IS UNIQUE;
```
From the backend folder:
```powershell
python -m app.publish_graph_cli --input ../artifacts/offline/snapshot.json
# Explicit write after confirming graph credentials/database and preview:
python -m app.publish_graph_cli --input ../artifacts/offline/snapshot.json --write
```
The library's graph_snapshot.query() supports fixed parameterized temporal, author and text filters in a READ session. Use only a read-only graph account for reads where feasible. The API still uses source snapshots and does not require Neo4j. Old graph snapshots intentionally remain; retention and deletion need separate operator policies. The transaction and read contracts have mocked-driver tests; live server validation, semantic review and LLM-planned GraphRAG are pending.
