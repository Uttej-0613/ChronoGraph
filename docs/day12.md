# Day 12 — Bounded multi-hop investigation paths

Day 12 extends the Day 11 temporal observation feed into bounded paths across
multiple entities. It is a retrieval primitive, not an LLM-generated answer.

## Run the tests

From the backend directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_investigation_paths.py -v
.\.venv\Scripts\python.exe -m pytest -q
```

These tests use a mocked Neo4j driver. They do not require a running Neo4j
instance and do not claim that a live graph has been populated.

## Use from Python

```python
from app.graph_connection import GraphSettings
from app.investigation_paths import InvestigationQuery, find_investigation_paths

result = find_investigation_paths(
    GraphSettings.from_env(),
    InvestigationQuery(
        start_entity_id="entity:<64 lowercase hex characters>",
        max_depth=3,
        source_type="slack",
        limit=25,
    ),
)

for path in result.paths:
    print(path.start_entity["name"], "->", path.end_entity["name"])
    for step in path.steps:
        print(step.timestamp, step.predicate, step.evidence, step.source["source_uri"])
```

## Safety and correctness guarantees

- The Cypher statement is fixed in application code; callers cannot submit
  query text, labels, relationship types, or procedures.
- Traversal depth is capped at five hops and result count at 100 paths.
- The query accepts only validated stable entity IDs and known source types.
- Every relationship must have an event timestamp, an allowed predicate, and
  a matching `SourceRecord` node.
- Every returned edge carries its exact evidence quote, source metadata,
  stable relationship ID and verification status.
- Paths must be chronological by event timestamp. Paths with repeated entity
  IDs are rejected to prevent cycles.
- Duplicate paths are removed by their ordered relationship IDs.
- All values are parameterized and executed in a Neo4j READ transaction.
- Timestamps are normalized to UTC; the end bound is exclusive.

## Scope and limitations

This feature reconstructs paths already represented in the graph. It does
not infer missing edges, resolve aliases, promote unreviewed candidates, or
claim that a candidate relationship is semantically true. Every edge retains
its existing verification status, including
`candidate_requires_semantic_review`.

A full result page sets `truncated_possible`; this is a warning, not a
pagination cursor. Path search can be expensive in a dense graph, so keep the
depth and result limits conservative and use a read-only Neo4j account.

The module is a tested service layer. It is not yet exposed through a public
HTTP investigation endpoint or rendered in a graph UI; those are separate
integration milestones.
