"""Temporal graph contracts for provenance-preserving candidate observations."""

import hashlib
import json
import unicodedata
from datetime import datetime, timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from .extraction import Entity, EntityType, Predicate, Triple
from .schemas import SourceRecord, SourceType

Verification = Literal["candidate_requires_semantic_review"]


def stable_id(namespace: str, *parts: str) -> str:
    payload = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return namespace + ":" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def entity_id(entity: Entity) -> str:
    # Name-based identity is provisional, not a verified person/account identity.
    normalized = unicodedata.normalize("NFC", entity.name.casefold())
    return stable_id("entity", entity.kind, normalized)


class CandidateTriple(Triple):
    source_record_id: str
    source_uri: str
    event_time: AwareDatetime
    extraction_model: str = Field(min_length=1, max_length=256)
    verification: Verification

    @field_validator("event_time")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class GraphEntity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^entity:[0-9a-f]{64}$")
    kind: EntityType
    name: str = Field(min_length=1, max_length=256)
    observed_at: AwareDatetime


class TemporalRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^relation:[0-9a-f]{64}$")
    subject_id: str = Field(pattern=r"^entity:[0-9a-f]{64}$")
    object_id: str = Field(pattern=r"^entity:[0-9a-f]{64}$")
    predicate: Predicate
    timestamp: AwareDatetime
    source_record_id: str
    source_uri: str
    source_type: SourceType
    evidence: str = Field(min_length=1, max_length=2000)
    extraction_model: str
    verification: Verification


class GraphObservation(BaseModel):
    """One source-backed relationship, with its endpoints and source artifact."""
    model_config = ConfigDict(extra="forbid")
    subject: GraphEntity
    object: GraphEntity
    relationship: TemporalRelationship
    source: SourceRecord


def prepare_observation(candidate: CandidateTriple, source: SourceRecord) -> GraphObservation:
    """Reject altered provenance and rebuild graph metadata from the original source."""
    if (candidate.source_record_id != source.id or candidate.source_uri != source.source_uri
            or candidate.event_time != source.occurred_at):
        raise ValueError("candidate provenance does not match source")
    if not candidate.evidence.strip() or candidate.evidence not in source.content:
        raise ValueError("candidate evidence is not an exact source quote")
    context = (source.author + "\n" + source.title + "\n" + source.content).casefold()
    if any(e.name.casefold() not in context for e in (candidate.subject, candidate.object)):
        raise ValueError("candidate entity not in source")

    timestamp = source.occurred_at
    subject = GraphEntity(id=entity_id(candidate.subject), kind=candidate.subject.kind,
                          name=candidate.subject.name, observed_at=timestamp)
    obj = GraphEntity(id=entity_id(candidate.object), kind=candidate.object.kind,
                      name=candidate.object.name, observed_at=timestamp)
    # Different sources or quotes stay as distinct parallel observations.
    rel_id = stable_id("relation", subject.id, candidate.predicate, obj.id,
                       source.id, timestamp.isoformat(), candidate.evidence)
    relationship = TemporalRelationship(
        id=rel_id, subject_id=subject.id, object_id=obj.id, predicate=candidate.predicate,
        timestamp=timestamp, source_record_id=source.id, source_uri=source.source_uri,
        source_type=source.source_type, evidence=candidate.evidence,
        extraction_model=candidate.extraction_model, verification=candidate.verification,
    )
    return GraphObservation(subject=subject, object=obj, relationship=relationship, source=source)
