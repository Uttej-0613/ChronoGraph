"""Authenticated HTTP boundary for the durable entity-alias review store."""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from .alias_store import SQLiteAliasStore
from .entity_resolution import AliasProposal, ReviewStatus

router = APIRouter(prefix="/api/v1/alias-reviews", tags=["alias reviews"])


class AliasProposalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    alias: str = Field(min_length=1, max_length=256)
    canonical_name: str = Field(min_length=1, max_length=256)
    kind: str = Field(min_length=1, max_length=64)
    source_record_ids: tuple[str, ...] = Field(min_length=1, max_length=100)


class AliasDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: ReviewStatus
    note: str | None = Field(default=None, max_length=2000)


def _reviewer(
    api_key: Annotated[str | None, Header(alias="X-Review-API-Key")] = None,
    reviewer_id: Annotated[str | None, Header(alias="X-Reviewer-ID")] = None,
) -> str:
    expected = os.getenv("CHRONOGRAPH_REVIEW_API_KEY", "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Alias review API is disabled until CHRONOGRAPH_REVIEW_API_KEY is configured.",
        )
    if not api_key or not hmac.compare_digest(api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid review API key is required.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    if not reviewer_id or not reviewer_id.strip() or len(reviewer_id) > 256:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A non-empty X-Reviewer-ID header is required.",
        )
    return reviewer_id.strip()


def _store() -> SQLiteAliasStore:
    path = os.getenv("CHRONOGRAPH_ALIAS_DB_PATH", "data/alias-reviews.sqlite3")
    return SQLiteAliasStore(Path(path))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_alias_proposal(
    payload: AliasProposalInput,
    reviewer: Annotated[str, Depends(_reviewer)],
) -> dict:
    del reviewer  # Authentication is required for writes; proposal authorship is not inferred.
    proposal = AliasProposal(**payload.model_dump())
    proposal_id = _store().create(proposal)
    return {"proposal_id": proposal_id, "status": ReviewStatus.PENDING.value}


@router.get("")
def list_alias_proposals(
    reviewer: Annotated[str, Depends(_reviewer)],
    review_status: ReviewStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict:
    del reviewer
    items = _store().list(review_status)[:limit]
    return {"items": [item.model_dump(mode="json") for item in items], "count": len(items)}


@router.post("/{proposal_id}/decision")
def decide_alias_proposal(
    proposal_id: str,
    payload: AliasDecisionInput,
    reviewer: Annotated[str, Depends(_reviewer)],
) -> dict:
    if payload.status == ReviewStatus.PENDING:
        raise HTTPException(status_code=422, detail="Decision must be approved or rejected.")
    try:
        proposal = _store().decide(proposal_id, payload.status, reviewer, payload.note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Alias proposal not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return proposal.model_dump(mode="json")


@router.get("/{proposal_id}/audit")
def get_alias_review_audit(
    proposal_id: str,
    reviewer: Annotated[str, Depends(_reviewer)],
) -> dict:
    del reviewer
    store = _store()
    if store.get(proposal_id) is None:
        raise HTTPException(status_code=404, detail="Alias proposal not found.")
    events = store.audit_events(proposal_id)
    return {"proposal_id": proposal_id, "events": events, "count": len(events)}
