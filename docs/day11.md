# Day 11 — Read-only temporal Cypher retrieval

Day 11 adds the first graph-reasoning read path. It retrieves source-backed
relationship observations from Neo4j in event-time order. It does not call an
LLM and does not generate Cypher from user text.

## Run the tests

From the backend directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_temporal_queries.py -v
.\.venv\Scripts\python.exe -m pytest -q
```

Neo4j is not required for the unit tests. They validate time normalization,
exclusive end bounds, input validation, parameterized Cypher, read-only
session mode, provenance fields and result truncation signaling.

## Use from Python

```python
from datetime import datetime, timezone
from app.graph_connection import GraphSettings
from app.temporal_queries import TemporalQuery, query_temporal_events

settings = GraphSettings.from_env()
result = query_temporal_events(
    settings,
    TemporalQuery(
        start_at=datetime(2023, 4, 1, tzinfo=timezone.utc),
        end_at=datetime(2023, 5, 1, tzinfo=timezone.utc),
        entity_id="entity:<64 lowercase hex characters>",
        limit=100,
    ),
)
for event in result.events:
    print(event.timestamp, event.predicate, event.evidence, event.source["source_uri"])
```

The time window is start-inclusive and end-exclusive. Results are ordered by
event timestamp then stable relationship ID. Filters cover an optional entity
endpoint and source type. The maximum page size is 500. If the page is full,
`truncated_possible` is true; this is a signal to narrow the time window, not
a cursor or proof that another page exists.

## Safety and semantics

- The query string is constant and application-owned. User values are passed
  only as Neo4j parameters.
- Relationship types are drawn from the fixed extraction predicate enum.
- Every result includes the source record, exact evidence quote and
  `candidate_requires_semantic_review` verification status.
- The database session explicitly uses READ access mode. Use a Neo4j account
  with read-only database privileges for defense in depth.
- No natural-language query routing, multi-hop traversal, identity resolution,
  effective-time semantics, or generated narrative is implemented yet.
- An event timestamp is when the source evidence occurred; it is not proof of
  when a decision became effective.

This is a bounded observation feed, not a complete investigation answer.
