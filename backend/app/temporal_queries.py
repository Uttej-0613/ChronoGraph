"""Bounded, read-only temporal graph retrieval for investigation workflows.

Cypher is a fixed application-owned statement. Callers can supply values only;
they cannot submit query text, labels, relationship types, or procedures.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any

from .graph_connection import GraphSettings, open_driver
from .schemas import SourceType
from .extraction import Predicate
from typing import get_args

MAX_RESULTS = 500
_ENTITY_ID = re.compile(r"^entity:[0-9a-f]{64}$")

TEMPORAL_EVENTS_QUERY = """
MATCH (subject:Entity)-[r]->(object:Entity)
MATCH (source:SourceRecord {id: r.source_record_id})
WHERE type(r) IN $predicates
  AND r.timestamp IS NOT NULL
  AND ($start_at IS NULL OR r.timestamp >= $start_at)
  AND ($end_at IS NULL OR r.timestamp < $end_at)
  AND ($entity_id IS NULL OR subject.id = $entity_id OR object.id = $entity_id)
  AND ($source_type IS NULL OR source.source_type = $source_type)
RETURN
  properties(subject) AS subject,
  properties(object) AS object,
  properties(r) AS relationship,
  type(r) AS predicate,
  properties(source) AS source
ORDER BY r.timestamp ASC, r.id ASC
LIMIT $limit
"""


@dataclass(frozen=True)
class TemporalQuery:
    """Inclusive start, exclusive end; all timestamps must be timezone-aware."""
    start_at: datetime | None = None
    end_at: datetime | None = None
    entity_id: str | None = None
    source_type: str | None = None
    limit: int = 100


@dataclass(frozen=True)
class TemporalEvent:
    id: str
    timestamp: str
    predicate: str
    subject: dict[str, Any]
    object: dict[str, Any]
    evidence: str
    source: dict[str, Any]
    verification: str


@dataclass(frozen=True)
class TemporalQueryResult:
    events: tuple[TemporalEvent, ...]
    limit: int
    truncated_possible: bool


def _utc(value: datetime | None, field: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def validate_query(query: TemporalQuery) -> dict[str, Any]:
    if type(query.limit) is not int or not 1 <= query.limit <= MAX_RESULTS:
        raise ValueError(f"limit must be an integer between 1 and {MAX_RESULTS}")
    start_at = _utc(query.start_at, "start_at")
    end_at = _utc(query.end_at, "end_at")
    if start_at is not None and end_at is not None and start_at >= end_at:
        raise ValueError("start_at must be earlier than end_at")
    if query.entity_id is not None and not _ENTITY_ID.fullmatch(query.entity_id):
        raise ValueError("entity_id is invalid")
    allowed_sources = {item.value for item in SourceType}
    if query.source_type is not None and query.source_type not in allowed_sources:
        raise ValueError("source_type is unsupported")
    return {
        "start_at": start_at,
        "end_at": end_at,
        "entity_id": query.entity_id,
        "source_type": query.source_type,
        "limit": query.limit,
        "predicates": list(get_args(Predicate)),
    }


def _iso(value: Any) -> str:
    if hasattr(value, "to_native"):
        value = value.to_native()
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("database returned a naive event timestamp")
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    raise ValueError("database returned an invalid event timestamp")


def _read_events(tx, params: dict[str, Any]) -> list[dict[str, Any]]:
    result = tx.run(TEMPORAL_EVENTS_QUERY, **params)
    try:
        return result.data()
    finally:
        result.consume()


def query_temporal_events(
    settings: GraphSettings,
    query: TemporalQuery = TemporalQuery(),
    *,
    driver_factory=open_driver,
) -> TemporalQueryResult:
    """Execute one bounded read transaction; never accepts caller-supplied Cypher."""
    params = validate_query(query)
    with driver_factory(settings) as driver:
        driver.verify_connectivity()
        with driver.session(database=settings.database, default_access_mode="READ") as session:
            rows = session.execute_read(_read_events, params)

    events = []
    for row in rows:
        relationship = row["relationship"]
        events.append(TemporalEvent(
            id=relationship["id"],
            timestamp=_iso(relationship["timestamp"]),
            predicate=row["predicate"],
            subject=dict(row["subject"]),
            object=dict(row["object"]),
            evidence=relationship["evidence"],
            source=dict(row["source"]),
            verification=relationship["verification"],
        ))
    return TemporalQueryResult(
        events=tuple(events),
        limit=query.limit,
        truncated_possible=len(events) == query.limit,
    )
