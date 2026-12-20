"""Explicit, parameterized Neo4j publication and read-only temporal evidence query.
No arbitrary Cypher, inferred triples, deletion, or LLM calls.
"""
from datetime import datetime
from hashlib import sha256
import json
from collections.abc import Sequence
from .schemas import SourceRecord
from .graph_connection import GraphSettings, open_driver

# Constraints are installed by an operator, not implicitly by the importer.
# ChronoEvidence uniqueness key: (snapshot_id, id).
UPSERT = """
UNWIND $records AS record
MERGE (e:ChronoEvidence {snapshot_id: $snapshot_id, id: record.id})
SET e.source_type = record.source_type, e.source_uri = record.source_uri,
    e.author = record.author, e.title = record.title, e.content = record.content,
    e.occurred_at = datetime(record.occurred_at),
    e.ingested_at = datetime(record.ingested_at)
MERGE (a:ChronoAuthorLabel {snapshot_id: $snapshot_id, label: record.author})
MERGE (a)-[:AUTHORED]->(e)
RETURN count(e) AS published
"""
SELECT = """
MATCH (a:ChronoAuthorLabel {snapshot_id: $snapshot_id})-[:AUTHORED]->(e:ChronoEvidence {snapshot_id: $snapshot_id})
WHERE ($start IS NULL OR e.occurred_at >= datetime($start))
  AND ($end IS NULL OR e.occurred_at <= datetime($end))
  AND ($author IS NULL OR toLower(a.label) = toLower($author))
  AND ($term IS NULL OR toLower(e.title + ' ' + e.content) CONTAINS toLower($term))
RETURN e.id AS id, e.source_type AS source_type, e.source_uri AS source_uri,
       e.title AS title, e.content AS content, e.author AS author,
       toString(e.occurred_at) AS occurred_at
ORDER BY e.occurred_at, e.id LIMIT $limit
"""
MAX_RECORDS = 10_000
def snapshot_payload(records: Sequence[SourceRecord]) -> tuple[str, list[dict]]:
    if len(records) > MAX_RECORDS or len({r.id for r in records}) != len(records):
        raise ValueError("invalid snapshot record count or repeated IDs")
    payload = [r.model_dump(mode="json") for r in sorted(records, key=lambda r: r.id)]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if len(canonical.encode("utf-8")) > 32 * 1024 * 1024:
        raise ValueError("snapshot too large")
    return sha256(canonical.encode("utf-8")).hexdigest(), payload

def _write(tx, snapshot_id, records):
    result = tx.run(UPSERT, snapshot_id=snapshot_id, records=records)
    published = result.single(strict=True)["published"]
    result.consume()
    if published != len(records):
        raise RuntimeError("unexpected graph publication count")
    return published

def publish(settings: GraphSettings, records: Sequence[SourceRecord], *, driver_factory=open_driver) -> dict:
    """One managed atomic write. Use a single authorized publisher; keep original source."""
    code, payload = snapshot_payload(records)
    if not payload:
        raise ValueError("empty snapshot")
    with driver_factory(settings) as driver:
        with driver.session(database=settings.database) as session:
            count = session.execute_write(_write, code, payload)
    return {"snapshot_id": code, "published": count}

def query(settings: GraphSettings, snapshot_id: str, *, start: datetime | None = None,
          end: datetime | None = None, author: str | None = None, term: str | None = None,
          limit: int = 20, driver_factory=open_driver) -> list[dict]:
    if len(snapshot_id) != 64 or any(c not in "0123456789abcdef" for c in snapshot_id):
        raise ValueError("invalid snapshot ID")
    if not 1 <= limit <= 100 or any(v is not None and len(v) > 256 for v in (author, term)):
        raise ValueError("invalid query bound")
    for value in (start, end):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("time bounds require timezone")
    if start is not None and end is not None and start > end:
        raise ValueError("start after end")
    params = {"snapshot_id": snapshot_id, "start": start.isoformat() if start else None,
              "end": end.isoformat() if end else None, "author": author, "term": term, "limit": limit}
    def read(tx):
        result = tx.run(SELECT, **params)
        rows = [dict(row) for row in result]
        result.consume()
        return rows
    with driver_factory(settings) as driver:
        with driver.session(database=settings.database, default_access_mode="READ") as session:
            return session.execute_read(read)
