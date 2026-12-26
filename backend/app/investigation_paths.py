"""Bounded, evidence-preserving multi-hop investigation paths.

The Cypher template is fixed and application-owned. Callers provide validated
values only; they cannot choose labels, relationship types, or query text.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any, Callable, Mapping

from .extraction import Predicate
from .graph_connection import GraphSettings, open_driver
from .schemas import SourceType

MAX_DEPTH = 5
MAX_PATHS = 100
_ENTITY_ID = re.compile(r"^entity:[0-9a-f]{64}$")

INVESTIGATION_PATHS_QUERY = """
MATCH p=(start:Entity {id: $start_entity_id})-[rels*1..5]->(end:Entity)
WHERE length(p) <= $max_depth
  AND start.id <> end.id
  AND all(n IN nodes(p) WHERE single(m IN nodes(p) WHERE m.id = n.id))
  AND all(r IN rels WHERE type(r) IN $predicates
      AND r.timestamp IS NOT NULL
      AND ($start_at IS NULL OR r.timestamp >= $start_at)
      AND ($end_at IS NULL OR r.timestamp < $end_at)
      AND ($source_type IS NULL OR r.source_type = $source_type))
  AND all(i IN range(0, size(rels) - 2)
      WHERE rels[i].timestamp <= rels[i + 1].timestamp)
WITH p, start, end, rels
ORDER BY rels[0].timestamp ASC, rels[-1].timestamp ASC, start.id, end.id
UNWIND range(0, size(rels) - 1) AS i
MATCH (source:SourceRecord {id: rels[i].source_record_id})
WITH p, i, rels, source
ORDER BY i
WITH p, collect({
    relationship: properties(rels[i]),
    predicate: type(rels[i]),
    source: properties(source)
}) AS edges
RETURN [n IN nodes(p) | properties(n)] AS nodes, edges
LIMIT $limit
"""


@dataclass(frozen=True)
class InvestigationQuery:
    start_entity_id: str
    max_depth: int = 3
    start_at: datetime | None = None
    end_at: datetime | None = None
    source_type: str | None = None
    limit: int = 25


@dataclass(frozen=True)
class InvestigationStep:
    relationship_id: str
    predicate: str
    timestamp: str
    subject: dict[str, Any]
    object: dict[str, Any]
    evidence: str
    source: dict[str, Any]
    verification: str


@dataclass(frozen=True)
class InvestigationPath:
    start_entity: dict[str, Any]
    end_entity: dict[str, Any]
    steps: tuple[InvestigationStep, ...]
    first_event_at: str
    last_event_at: str


@dataclass(frozen=True)
class InvestigationResult:
    paths: tuple[InvestigationPath, ...]
    limit: int
    truncated_possible: bool


def _utc(value: datetime | None, field: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def validate_investigation(query: InvestigationQuery) -> dict[str, Any]:
    if not isinstance(query, InvestigationQuery):
        raise ValueError("query must be an InvestigationQuery")
    if not isinstance(query.start_entity_id, str) or not _ENTITY_ID.fullmatch(query.start_entity_id):
        raise ValueError("start_entity_id is invalid")
    if type(query.max_depth) is not int or not 1 <= query.max_depth <= MAX_DEPTH:
        raise ValueError(f"max_depth must be an integer between 1 and {MAX_DEPTH}")
    if type(query.limit) is not int or not 1 <= query.limit <= MAX_PATHS:
        raise ValueError(f"limit must be an integer between 1 and {MAX_PATHS}")
    start_at = _utc(query.start_at, "start_at")
    end_at = _utc(query.end_at, "end_at")
    if start_at is not None and end_at is not None and start_at >= end_at:
        raise ValueError("start_at must be earlier than end_at")
    allowed_sources = {item.value for item in SourceType}
    if query.source_type is not None and query.source_type not in allowed_sources:
        raise ValueError("source_type is unsupported")
    return {
        "start_entity_id": query.start_entity_id,
        "max_depth": query.max_depth,
        "start_at": start_at,
        "end_at": end_at,
        "source_type": query.source_type,
        "limit": query.limit,
        "predicates": list(Predicate.__args__),
    }


def _iso(value: Any) -> str:
    if hasattr(value, "to_native"):
        value = value.to_native()
    if isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None:
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    raise ValueError("database returned an invalid or timezone-naive path timestamp")


def _materialize_path(row: Mapping[str, Any], max_depth: int) -> InvestigationPath:
    nodes = row.get("nodes")
    edges = row.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("database returned an invalid path shape")
    if not 1 <= len(edges) <= max_depth or len(nodes) != len(edges) + 1:
        raise ValueError("database returned an invalid path length")
    node_ids = [node.get("id") for node in nodes if isinstance(node, dict)]
    if len(node_ids) != len(nodes) or len(set(node_ids)) != len(node_ids):
        raise ValueError("database returned a cyclic or invalid entity path")

    steps = []
    previous_time = None
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise ValueError("database returned an invalid edge")
        relationship = edge.get("relationship")
        source = edge.get("source")
        predicate = edge.get("predicate")
        if not isinstance(relationship, dict) or not isinstance(source, dict):
            raise ValueError("path edge is missing relationship or source provenance")
        if predicate not in Predicate.__args__:
            raise ValueError("path contains an unsupported relationship type")
        if relationship.get("source_record_id") != source.get("id"):
            raise ValueError("path edge source provenance does not match")
        evidence = relationship.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("path edge is missing its evidence quote")
        timestamp = _iso(relationship.get("timestamp"))
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if previous_time is not None and parsed < previous_time:
            raise ValueError("path events are not chronologically ordered")
        previous_time = parsed
        relationship_id = relationship.get("id")
        if not isinstance(relationship_id, str) or not relationship_id:
            raise ValueError("path edge is missing a stable relationship ID")
        steps.append(InvestigationStep(
            relationship_id=relationship_id,
            predicate=predicate,
            timestamp=timestamp,
            subject=dict(nodes[index]),
            object=dict(nodes[index + 1]),
            evidence=evidence,
            source=dict(source),
            verification=str(relationship.get("verification", "unknown")),
        ))
    return InvestigationPath(
        start_entity=dict(nodes[0]),
        end_entity=dict(nodes[-1]),
        steps=tuple(steps),
        first_event_at=steps[0].timestamp,
        last_event_at=steps[-1].timestamp,
    )


def _read_paths(tx, params: dict[str, Any]) -> list[dict[str, Any]]:
    result = tx.run(INVESTIGATION_PATHS_QUERY, **params)
    try:
        return result.data()
    finally:
        result.consume()


def find_investigation_paths(
    settings: GraphSettings,
    query: InvestigationQuery,
    *,
    driver_factory: Callable = open_driver,
) -> InvestigationResult:
    """Return source-backed chronological paths in one bounded READ transaction."""
    params = validate_investigation(query)
    with driver_factory(settings) as driver:
        driver.verify_connectivity()
        with driver.session(database=settings.database, default_access_mode="READ") as session:
            rows = session.execute_read(_read_paths, params)

    paths = []
    seen = set()
    for row in rows:
        path = _materialize_path(row, query.max_depth)
        signature = tuple(step.relationship_id for step in path.steps)
        if signature in seen:
            continue
        seen.add(signature)
        paths.append(path)
    paths.sort(key=lambda path: (
        path.first_event_at,
        path.last_event_at,
        tuple(step.relationship_id for step in path.steps),
    ))
    paths = paths[:query.limit]
    return InvestigationResult(
        paths=tuple(paths),
        limit=query.limit,
        truncated_possible=len(paths) == query.limit,
    )
