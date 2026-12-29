"""Human-reviewed cross-source entity aliases; never auto-merge identities.

Entity IDs remain provisional name-based graph IDs. This module records an
explicit review decision before exposing an alias-to-canonical mapping.
"""
from __future__ import annotations

import re
import unicodedata
from enum import Enum
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .extraction import EntityType
from .extraction import Entity
from .temporal_graph import entity_id

class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AliasProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    alias: str = Field(min_length=1, max_length=256)
    canonical_name: str = Field(min_length=1, max_length=256)
    kind: EntityType
    source_record_ids: tuple[str, ...] = Field(min_length=1, max_length=100)
    status: ReviewStatus = ReviewStatus.PENDING
    reviewer: str | None = Field(default=None, min_length=1, max_length=256)
    review_note: str | None = Field(default=None, max_length=2000)

    @field_validator("source_record_ids")
    @classmethod
    def unique_sources(cls, value):
        if (any(not re.fullmatch(r"[a-z0-9][a-z0-9:_-]{0,255}", item) for item in value)
                or len(set(value)) != len(value)):
            raise ValueError("source_record_ids must be valid, non-empty and unique")
        return value

    @model_validator(mode="after")
    def decision_requires_reviewer(self):
        if self.status != ReviewStatus.PENDING and not self.reviewer:
            raise ValueError("approved or rejected proposals require a reviewer")
        return self


def normalize_alias(value: str) -> str:
    """Unicode NFC + casefold + collapsed whitespace; punctuation is retained."""
    if not isinstance(value, str):
        raise ValueError("alias must be a string")
    normalized = " ".join(unicodedata.normalize("NFC", value).casefold().split())
    if not normalized or len(normalized) > 256:
        raise ValueError("alias must contain 1 to 256 normalized characters")
    return normalized


def decide_alias(proposal: AliasProposal, status: ReviewStatus, reviewer: str,
                 note: str | None = None) -> AliasProposal:
    """Return a reviewed immutable proposal; no database or graph mutation occurs."""
    if proposal.status != ReviewStatus.PENDING:
        raise ValueError("only pending alias proposals can be reviewed")
    if status == ReviewStatus.PENDING:
        raise ValueError("review decision must be approved or rejected")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer is required")
    return AliasProposal.model_validate({
        **proposal.model_dump(),
        "status": status,
        "reviewer": reviewer.strip(),
        "review_note": note,
    })


def build_alias_index(proposals: Iterable[AliasProposal]) -> dict[tuple[str, str], str]:
    """Build kind-scoped alias -> provisional canonical entity ID from approvals only.

    Conflicting approved mappings fail closed. Pending and rejected proposals
    never affect identity resolution.
    """
    index: dict[tuple[str, str], str] = {}
    for proposal in proposals:
        if proposal.status != ReviewStatus.APPROVED:
            continue
        alias_key = (proposal.kind, normalize_alias(proposal.alias))
        canonical_id = entity_id(Entity(name=proposal.canonical_name, kind=proposal.kind))
        previous = index.get(alias_key)
        if previous is not None and previous != canonical_id:
            raise ValueError("conflicting approved aliases require manual reconciliation")
        index[alias_key] = canonical_id
        canonical_key = (proposal.kind, normalize_alias(proposal.canonical_name))
        previous_canonical = index.get(canonical_key)
        if previous_canonical is not None and previous_canonical != canonical_id:
            raise ValueError("canonical alias conflicts with an existing approved mapping")
        index[canonical_key] = canonical_id
    return index


def resolve_entity_name(name: str, kind: EntityType,
                        proposals: Iterable[AliasProposal]) -> str | None:
    """Return an approved canonical entity ID, or None when review is absent."""
    return build_alias_index(proposals).get((kind, normalize_alias(name)))
