"""Atomic, idempotent persistence of validated evidence and graph candidates."""

from dataclasses import dataclass
from typing import get_args

from .extraction import EntityType, Predicate
from .graph_connection import GraphSettings, open_driver
from .schemas import SourceRecord
from .temporal_graph import CandidateTriple, GraphObservation, prepare_observation, stable_id

MAX_RECORDS = 5000
MAX_CANDIDATES = 20000

SOURCE_QUERY = """
MERGE (s:SourceRecord {id: $id})
ON CREATE SET s += $properties, s.fingerprint = $fingerprint
WITH s WHERE s.fingerprint = $fingerprint
SET s.ingested_at = CASE WHEN s.ingested_at > $ingested_at
                         THEN $ingested_at ELSE s.ingested_at END
RETURN s.id AS id
"""

# Only schema-controlled labels and relationship types are interpolated.
ENTITY_QUERIES = {
    kind: f"""
MERGE (n:Entity {{id: $id}})
ON CREATE SET n.kind = $kind, n.name = $name,
              n.first_seen_at = $observed_at, n.last_seen_at = $observed_at
WITH n WHERE n.kind = $kind
SET n:{kind},
    n.first_seen_at = CASE WHEN n.first_seen_at > $observed_at
                           THEN $observed_at ELSE n.first_seen_at END,
    n.last_seen_at = CASE WHEN n.last_seen_at < $observed_at
                          THEN $observed_at ELSE n.last_seen_at END
RETURN n.id AS id
""" for kind in get_args(EntityType)
}

RELATION_QUERIES = {
    predicate: f"""
MATCH (a:Entity {{id: $subject_id}}), (b:Entity {{id: $object_id}})
MATCH (s:SourceRecord {{id: $source_record_id}})
MERGE (a)-[r:{predicate} {{id: $id}}]->(b)
ON CREATE SET r += $properties
WITH r, s
WHERE r.source_record_id = s.id AND r.timestamp = $timestamp
      AND r.source_uri = $source_uri AND r.evidence = $evidence
RETURN r.id AS id
""" for predicate in get_args(Predicate)
}


@dataclass(frozen=True)
class ImportSummary:
    records: int
    entities: int
    relationships: int


def prepare_batch(snapshot: dict, extraction: dict) -> tuple[list[SourceRecord], list[GraphObservation]]:
    """Validate the entire input before opening a database connection."""
    raw_records = snapshot.get("records")
    raw_triples = extraction.get("triples")
    if not isinstance(raw_records, list) or not isinstance(raw_triples, list):
        raise ValueError("expected records and triples arrays")
    if len(raw_records) > MAX_RECORDS or len(raw_triples) > MAX_CANDIDATES:
        raise ValueError("batch too large")
    if type(extraction.get("records_processed")) is not int or extraction["records_processed"] != len(raw_records):
        raise ValueError("extraction record count does not match snapshot")
    model = extraction.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("extraction model is missing")
    records = [SourceRecord.model_validate(row) for row in raw_records]
    by_id = {record.id: record for record in records}
    if len(by_id) != len(records):
        raise ValueError("duplicate source record ID")
    unique = {}
    for raw in raw_triples:
        candidate = CandidateTriple.model_validate(raw)
        source = by_id.get(candidate.source_record_id)
        if source is None or candidate.extraction_model != model:
            raise ValueError("candidate source or extraction model does not match batch")
        obs = prepare_observation(candidate, source)
        unique.setdefault(obs.relationship.id, obs)
    return sorted(records, key=lambda row: row.id), sorted(unique.values(), key=lambda row: row.relationship.id)


def _require_id(tx, query: str, expected: str, **params) -> None:
    result = tx.run(query, **params)
    record = result.single()
    result.consume()
    if record is None or record["id"] != expected:
        raise ValueError("graph write conflict or missing endpoint")


def _write_batch(tx, records: list[SourceRecord], observations: list[GraphObservation]) -> None:
    for source in records:
        props = source.model_dump(mode="python", exclude={"id"})
        props["source_type"] = source.source_type.value
        # The upload time is not evidence identity; preserve earliest ingestion.
        canonical = source.model_dump_json(exclude={"ingested_at"})
        _require_id(tx, SOURCE_QUERY, source.id, id=source.id, properties=props,
                    fingerprint=stable_id("source", canonical), ingested_at=source.ingested_at)
    # Consistent ordering helps avoid lock contention between imports.
    entities = sorted((entity for obs in observations for entity in (obs.subject, obs.object)),
                      key=lambda entity: (entity.id, entity.observed_at, entity.name))
    for entity in entities:
        _require_id(tx, ENTITY_QUERIES[entity.kind], entity.id, **entity.model_dump())
    for obs in observations:
        rel = obs.relationship
        props = rel.model_dump(exclude={"id", "subject_id", "object_id", "predicate"})
        props["source_type"] = rel.source_type.value
        _require_id(tx, RELATION_QUERIES[rel.predicate], rel.id, id=rel.id,
                    subject_id=rel.subject_id, object_id=rel.object_id,
                    source_record_id=rel.source_record_id, source_uri=rel.source_uri,
                    timestamp=rel.timestamp, evidence=rel.evidence, properties=props)


def persist_batch(settings: GraphSettings, snapshot: dict, extraction: dict, *, driver_factory=open_driver) -> ImportSummary:
    """Write the full batch or roll it back; requires Day 9 schema installed."""
    records, observations = prepare_batch(snapshot, extraction)
    entities = {e.id for obs in observations for e in (obs.subject, obs.object)}
    with driver_factory(settings) as driver:
        driver.verify_connectivity()
        with driver.session(database=settings.database, default_access_mode="WRITE") as session:
            session.execute_write(_write_batch, records, observations)
    return ImportSummary(len(records), len(entities), len(observations))
