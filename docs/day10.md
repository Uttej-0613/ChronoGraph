# Day 10 — Graph persistence

After Day 8 connection setup and Day 9 schema initialization, import the
Day 5 snapshot and the matching Day 6 candidates from the backend directory:

```powershell
.\.venv\Scripts\python.exe -m app.schema_cli
.\.venv\Scripts\python.exe -m app.persist_cli
```

The defaults are artifacts/offline/snapshot.json and
artifacts/extraction/candidates.json at the repository root. Override with
--snapshot and --candidates if needed. Generate these files with Day 5 and
Day 6 commands first. The loader does not invoke an LLM itself.

Each import validates the complete batch before connecting. It persists
source records even when no candidate was extracted, merges entities by
provisional identity, and merges directed observations by their stable IDs.
Event timestamps are native Neo4j datetime values. Entity first_seen_at and
last_seen_at track the earliest and latest observed event. All values are
parameterized, with only allowlisted labels and relationship types.

Exact replays do not duplicate graph objects. An existing source ID with
different evidence fields is treated as a conflict; the whole batch rolls
back. The earliest ingestion timestamp is kept, and the first extraction
model for a repeated observation is retained. Corrected source versions,
verified identity resolution, concurrent-import retry policy, and semantic
review are not implemented. Run only against the initialized project schema.
Limits: 5,000 records and 20,000 candidates per import; each JSON file may
be at most 128 MiB. Smaller batches are recommended on low-memory machines.

The CLI prints counts processed, not insertion counts or total graph size.
All assertions still carry candidate_requires_semantic_review.

CI uses a disposable Neo4j database to test replay, event-time bounds,
source resolution and transaction rollback with synthetic records. To run
the live test manually, use a disposable database, set CHRONOGRAPH_NEO4J_TEST=1
and run python -m unittest discover -s tests -p test_graph_store.py -v.

Next: read-only temporal Cypher queries.
