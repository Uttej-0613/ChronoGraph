"""Deterministic routing for supported ChronoGraph question types.

This module chooses among application-owned retrieval plans. It never builds
Cypher, calls an LLM, or treats user text as executable instructions.
"""
from dataclasses import dataclass
from enum import Enum
import re

from .schemas import SourceType

MAX_QUERY_LENGTH = 500
_ENTITY_ID = re.compile(r"\bentity:[0-9a-f]{64}\b")
_PATH_TERMS = (
    "how connected", "connection path", "relationship path", "chain of",
    "path between", "investigation path", "multi-hop", "multihop",
    "how is this connected", "how are these connected", "connection between", "what connects", "how are these related",
)
_TEMPORAL_TERMS = (
    "timeline", "chronology", "chronological", "sequence of events",
    "before", "after", "during", "between", "when did", "over time",
)


class QueryType(str, Enum):
    EVIDENCE_SEARCH = "evidence_search"
    TEMPORAL_EVENTS = "temporal_events"
    INVESTIGATION_PATHS = "investigation_paths"


@dataclass(frozen=True)
class QueryRequest:
    text: str
    source_type: str | None = None
    limit: int = 50
    entity_id: str | None = None


@dataclass(frozen=True)
class QueryPlan:
    query_type: QueryType
    original_query: str
    normalized_query: str
    entity_id: str | None
    source_type: str | None
    limit: int
    requires_entity_id: bool
    explanation: str


def route_query(request: QueryRequest) -> QueryPlan:
    """Map a bounded user question to a fixed retrieval type."""
    if not isinstance(request, QueryRequest):
        raise ValueError("request must be a QueryRequest")
    if not isinstance(request.text, str):
        raise ValueError("query text must be a string")
    text = request.text.strip()
    if not text or len(text) > MAX_QUERY_LENGTH:
        raise ValueError(f"query text must contain 1 to {MAX_QUERY_LENGTH} characters")
    if type(request.limit) is not int or not 1 <= request.limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    allowed_sources = {item.value for item in SourceType}
    if request.source_type is not None and request.source_type not in allowed_sources:
        raise ValueError("source_type is unsupported")

    normalized = " ".join(text.casefold().split())
    entity_match = _ENTITY_ID.search(normalized)
    embedded_entity_id = entity_match.group(0) if entity_match else None
    if request.entity_id is not None and not _ENTITY_ID.fullmatch(request.entity_id):
        raise ValueError("entity_id must use entity:<64 lowercase hex> format")
    if request.entity_id and embedded_entity_id and request.entity_id != embedded_entity_id:
        raise ValueError("conflicting entity IDs were supplied")
    entity_id = request.entity_id or embedded_entity_id

    if any(term in normalized for term in _PATH_TERMS):
        query_type = QueryType.INVESTIGATION_PATHS
        explanation = "A relationship-chain question selects bounded multi-hop retrieval."
        requires_entity_id = True
    elif any(term in normalized for term in _TEMPORAL_TERMS):
        query_type = QueryType.TEMPORAL_EVENTS
        explanation = "A time-ordering question selects bounded temporal event retrieval."
        requires_entity_id = False
    else:
        query_type = QueryType.EVIDENCE_SEARCH
        explanation = "The question selects lexical evidence retrieval by default."
        requires_entity_id = False

    return QueryPlan(
        query_type=query_type,
        original_query=text,
        normalized_query=normalized,
        entity_id=entity_id,
        source_type=request.source_type,
        limit=request.limit,
        requires_entity_id=requires_entity_id,
        explanation=explanation,
    )


def validate_plan(plan: QueryPlan) -> None:
    """Fail closed when a path plan lacks its required stable entity ID."""
    if not isinstance(plan, QueryPlan):
        raise ValueError("plan must be a QueryPlan")
    if plan.query_type == QueryType.INVESTIGATION_PATHS:
        if plan.entity_id is None or not _ENTITY_ID.fullmatch(plan.entity_id):
            raise ValueError("investigation path queries require a stable entity:<64 hex> ID")
