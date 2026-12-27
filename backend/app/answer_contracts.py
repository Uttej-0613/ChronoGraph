"""Strict evidence-linked answer contract for ChronoGraph.

The contract validates attribution and provenance; it does not claim that
candidate relationships are semantically true or generate answer text.
"""
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class EvidenceReference:
    evidence_id: str
    source_record_id: str
    source_uri: str
    quote: str
    verification: str


@dataclass(frozen=True)
class AnswerClaim:
    claim_id: str
    text: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class GroundedAnswer:
    claims: tuple[AnswerClaim, ...]
    evidence: tuple[EvidenceReference, ...]
    coverage_gaps: tuple[str, ...] = ()


def validate_grounded_answer(answer: GroundedAnswer) -> GroundedAnswer:
    """Reject claims without exact, known evidence references."""
    if not isinstance(answer, GroundedAnswer):
        raise ValueError("answer must be a GroundedAnswer")
    evidence_by_id = {}
    for item in answer.evidence:
        if not item.evidence_id or item.evidence_id in evidence_by_id:
            raise ValueError("evidence IDs must be non-empty and unique")
        if not item.source_record_id or not item.source_uri.strip():
            raise ValueError("evidence must retain source record ID and source URI")
        if not item.quote.strip():
            raise ValueError("evidence quote must not be empty")
        if not item.verification.strip():
            raise ValueError("evidence verification status must not be empty")
        evidence_by_id[item.evidence_id] = item

    claim_ids = set()
    for claim in answer.claims:
        if not claim.claim_id or claim.claim_id in claim_ids:
            raise ValueError("claim IDs must be non-empty and unique")
        claim_ids.add(claim.claim_id)
        if not claim.text.strip():
            raise ValueError("claim text must not be empty")
        if not claim.evidence_ids:
            raise ValueError("every answer claim must cite at least one evidence item")
        if len(set(claim.evidence_ids)) != len(claim.evidence_ids):
            raise ValueError("claim evidence references must be unique")
        missing = set(claim.evidence_ids) - evidence_by_id.keys()
        if missing:
            raise ValueError("claim references unknown evidence IDs")

    if answer.claims and not answer.evidence:
        raise ValueError("claims cannot exist without evidence")
    if any(not gap.strip() for gap in answer.coverage_gaps):
        raise ValueError("coverage gaps must be non-empty descriptions")
    return answer


def build_evidence_index(items: Iterable[EvidenceReference]) -> dict[str, EvidenceReference]:
    """Build a validated lookup for citation rendering."""
    evidence = tuple(items)
    validated = validate_grounded_answer(GroundedAnswer((), evidence))
    return {item.evidence_id: item for item in validated.evidence}
