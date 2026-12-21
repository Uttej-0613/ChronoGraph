# Day 9 — Temporal knowledge graph schema

The graph represents observations, not established facts. A source record and
one relationship candidate become two provisional entities and a directed
relationship. Parallel observations from different sources or different
quotes are retained.

## Schema

- Nodes carry the common `Entity` label plus a domain label (Person,
  Technology, ArchitecturePattern, Issue, Commit, PullRequest or Decision).
  Properties: id, kind, name, first_seen_at and last_seen_at. At observation
  level the latter two equal observed_at; Day 10 will update their min/max.
- SourceRecord nodes retain id, source_type, source_uri, author, title,
  content, occurred_at and ingested_at.
- Directed relationships use the eight fixed predicates from extraction.
  Each carries id, timestamp, source_record_id, source_uri, source_type,
  evidence, extraction_model and verification (candidate_requires_semantic_review).
- Neo4j persistence must write temporal fields as native datetime values.
  The relationship's source_record_id resolves to SourceRecord.id.
- Entity id = hash of kind and NFC/case-folded name (provisional; names
  can collide across people or repositories; real identity resolution is
  deferred). Relationship id = hash of endpoints, predicate, source ID,
  UTC event time and exact evidence quote; retries are stable.

Example (synthetic): (Engineer A)-[:ADVOCATED_FOR {timestamp: 2023-04-12,
source_record_id: slack:example}]->(GCP). A later source creates a distinct
edge, not an overwrite of the April observation.

No calibrated confidence or channel metadata currently exists in the
extraction contract; neither is fabricated. Source type and URI are retained.
The source timestamp measures when the evidence occurred, not when an
architecture decision became effective. Confidence and identity resolution
require separate evidence.

## Install schema

After Day 8 setup, run from backend (with Neo4j environment configured):

```powershell
.\.venv\Scripts\python.exe -m app.schema_cli
```

The initializer creates 10 uniqueness constraints (two node labels and eight
relationship types) and 10 range indexes. It waits for indexes and verifies
names, and can be rerun safely. Neo4j Community uniqueness constraints
do not require the property to exist; the Python observation contract and
future persistence layer enforce mandatory fields. Schema initialization
requires write/schema privileges and does not load graph data. Use a fresh
development database; the check verifies names, not the definition of
pre-existing same-named objects.

CI runs schema initialization twice against a disposable Neo4j container.
Day 10 will implement graph persistence and transaction-safe upserts.

Reference: [Neo4j 5 constraints](https://neo4j.com/docs/cypher-manual/5/constraints/create-constraints/)
and [indexes](https://neo4j.com/docs/cypher-manual/5/indexes/syntax/).
