"""FastAPI orchestration for evidence-first investigations.

This endpoint connects the deterministic Day 13 router to the existing
bounded retrieval services. It returns structured source-backed material;
it does not synthesize narrative conclusions or execute user-provided Cypher.
"""
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .answer_contracts import EvidenceReference, GroundedAnswer, validate_grounded_answer
from .graph_connection import GraphConfigurationError, GraphSettings
from .investigation_paths import InvestigationQuery, find_investigation_paths
from .query_router import QueryRequest, QueryType, route_query, validate_plan
from .schemas import SourceType
from .search import search_records
from .storage import load_records
from .temporal_queries import TemporalQuery, query_temporal_events

logger = logging.getLogger(__name__)
router = APIRouter()


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=500)
    entity_id: str | None = Field(
        default=None, pattern=r"^entity:[0-9a-f]{64}$"
    )
    start_at: datetime | None = None
    end_at: datetime | None = None
    source_type: SourceType | None = None
    limit: int = Field(default=25, ge=1, le=100)
    max_depth: int = Field(default=3, ge=1, le=5)

    @model_validator(mode="after")
    def validate_time_window(self):
        for name in ("start_at", "end_at"):
            value = getattr(self, name)
            if value is not None and (value.tzinfo is None or value.utcoffset() is None):
                raise ValueError(f"{name} must include a timezone")
        if self.start_at is not None and self.end_at is not None:
            if self.start_at >= self.end_at:
                raise ValueError("start_at must be earlier than end_at")
        return self


class EvidenceItem(BaseModel):
    evidence_id: str
    source_record_id: str
    source_uri: str
    quote: str
    verification: str


class InvestigationResponse(BaseModel):
    query_type: QueryType
    question: str
    explanation: str
    claims: list[dict[str, Any]]
    evidence: list[EvidenceItem]
    result: dict[str, Any]
    coverage_gaps: list[str]
    truncated_possible: bool


def _evidence_id(source_record_id: str, relationship_id: str = "") -> str:
    digest = sha256(f"{source_record_id}\0{relationship_id}".encode("utf-8")).hexdigest()
    return f"evidence:{digest}"


def _evidence(source_record_id: str, source_uri: str, quote: str,
              verification: str, relationship_id: str = "") -> EvidenceReference:
    return EvidenceReference(
        evidence_id=_evidence_id(source_record_id, relationship_id),
        source_record_id=source_record_id,
        source_uri=source_uri,
        quote=quote,
        verification=verification,
    )


@router.post("/api/v1/investigations", response_model=InvestigationResponse)
def create_investigation(request: InvestigationRequest) -> InvestigationResponse:
    """Route and execute one bounded investigation; return source-linked results."""
    routing_text = request.question
    if request.entity_id:
        routing_text = f"{routing_text} {request.entity_id}"

    try:
        plan = route_query(QueryRequest(
            text=routing_text,
            source_type=request.source_type.value if request.source_type else None,
            limit=request.limit,
        ))
        validate_plan(plan)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    selected_entity = request.entity_id or plan.entity_id
    if request.entity_id and plan.entity_id and request.entity_id != plan.entity_id:
        raise HTTPException(status_code=422, detail="Conflicting entity IDs were supplied")

    evidence_by_id: dict[str, EvidenceReference] = {}
    gaps: list[str] = []
    result: dict[str, Any]
    truncated = False

    if plan.query_type == QueryType.EVIDENCE_SEARCH:
        records = search_records(
            list(load_records()), request.question, request.source_type
        )
        if request.start_at is not None:
            records = [r for r in records if r.occurred_at >= request.start_at]
        if request.end_at is not None:
            records = [r for r in records if r.occurred_at < request.end_at]
        records = records[:request.limit]
        for record in records:
            item = _evidence(
                record.id, record.source_uri, record.content, "original_source_record"
            )
            evidence_by_id[item.evidence_id] = item
        result = {
            "records": [record.model_dump(mode="json") for record in records],
            "count": len(records),
        }
        if not records:
            gaps.append("No matching source records were found in the available fixture dataset.")
    else:
        try:
            settings = GraphSettings.from_env()
            if plan.query_type == QueryType.TEMPORAL_EVENTS:
                graph_result = query_temporal_events(settings, TemporalQuery(
                    start_at=request.start_at,
                    end_at=request.end_at,
                    entity_id=selected_entity,
                    source_type=request.source_type.value if request.source_type else None,
                    limit=min(request.limit, 100),
                ))
                events = [asdict(event) for event in graph_result.events]
                for event in graph_result.events:
                    item = _evidence(
                        event.source.get("id", ""),
                        event.source.get("source_uri", ""),
                        event.evidence,
                        event.verification,
                        event.id,
                    )
                    evidence_by_id[item.evidence_id] = item
                result = {"events": events, "count": len(events)}
                truncated = graph_result.truncated_possible
                if not events:
                    gaps.append("No matching temporal graph events were found for the supplied filters.")
            else:
                if selected_entity is None:
                    raise HTTPException(
                        status_code=422,
                        detail="Investigation path queries require entity_id in entity:<64 lowercase hex> format",
                    )
                graph_result = find_investigation_paths(settings, InvestigationQuery(
                    start_entity_id=selected_entity,
                    max_depth=request.max_depth,
                    start_at=request.start_at,
                    end_at=request.end_at,
                    source_type=request.source_type.value if request.source_type else None,
                    limit=request.limit,
                ))
                paths = [asdict(path) for path in graph_result.paths]
                for path in graph_result.paths:
                    for step in path.steps:
                        item = _evidence(
                            step.source.get("id", ""),
                            step.source.get("source_uri", ""),
                            step.evidence,
                            step.verification,
                            step.relationship_id,
                        )
                        evidence_by_id[item.evidence_id] = item
                result = {"paths": paths, "count": len(paths)}
                truncated = graph_result.truncated_possible
                if not paths:
                    gaps.append("No source-backed investigation paths were found for the supplied filters.")
        except HTTPException:
            raise
        except GraphConfigurationError as exc:
            raise HTTPException(
                status_code=503,
                detail="Graph retrieval is not configured. Configure Neo4j connection settings.",
            ) from exc
        except Exception as exc:
            logger.exception("Investigation graph retrieval failed")
            raise HTTPException(
                status_code=503,
                detail="Graph retrieval is temporarily unavailable. Check Neo4j connectivity and server logs.",
            ) from exc

    # The API returns evidence, not generated claims. The shared contract still
    # validates every evidence reference before anything is serialized.
    evidence = list(evidence_by_id.values())
    try:
        validate_grounded_answer(GroundedAnswer((), tuple(evidence), tuple(gaps)))
    except ValueError as exc:
        logger.exception("Investigation evidence contract validation failed")
        raise HTTPException(status_code=500, detail="Retrieved evidence failed validation") from exc

    return InvestigationResponse(
        query_type=plan.query_type,
        question=request.question,
        explanation=plan.explanation,
        claims=[],
        evidence=[EvidenceItem(**asdict(item)) for item in evidence],
        result=result,
        coverage_gaps=gaps,
        truncated_possible=truncated,
    )
