import pytest
from pydantic import ValidationError

from app.entity_resolution import (
    AliasProposal, ReviewStatus, build_alias_index, decide_alias,
    normalize_alias, resolve_entity_name,
)
from app.temporal_graph import entity_id
from app.extraction import Entity

def proposal(alias="GCP", canonical="Google Cloud Platform", kind="Technology"):
    return AliasProposal(alias=alias, canonical_name=canonical, kind=kind,
                         source_record_ids=("slack:1", "github:2"))

def test_normalization_is_unicode_casefolded_and_whitespace_collapsed():
    assert normalize_alias("  ＧＣＰ  ") == "ｇｃｐ"
    assert normalize_alias("Google   Cloud") == "google cloud"

def test_pending_proposal_does_not_resolve_identity():
    item = proposal()
    assert resolve_entity_name("GCP", "Technology", [item]) is None

def test_approved_alias_resolves_to_provisional_canonical_id():
    item = decide_alias(proposal(), ReviewStatus.APPROVED, "reviewer-1", "Same platform.")
    expected = entity_id(Entity(name="Google Cloud Platform", kind="Technology"))
    assert resolve_entity_name("gcp", "Technology", [item]) == expected
    assert resolve_entity_name("Google Cloud Platform", "Technology", [item]) == expected

def test_rejected_proposal_never_resolves():
    item = decide_alias(proposal(), ReviewStatus.REJECTED, "reviewer-1", "Different product.")
    assert resolve_entity_name("GCP", "Technology", [item]) is None

def test_kind_scope_prevents_cross_type_merge():
    item = decide_alias(proposal(kind="Technology"), ReviewStatus.APPROVED, "reviewer")
    assert resolve_entity_name("GCP", "Person", [item]) is None

def test_conflicting_approved_aliases_fail_closed():
    first = decide_alias(proposal(canonical="Google Cloud Platform"),
                         ReviewStatus.APPROVED, "reviewer")
    second = decide_alias(proposal(canonical="Google Cloud Provider"),
                          ReviewStatus.APPROVED, "reviewer")
    with pytest.raises(ValueError, match="conflicting approved aliases"):
        build_alias_index([first, second])

def test_only_pending_proposals_can_be_reviewed_twice():
    item = decide_alias(proposal(), ReviewStatus.APPROVED, "reviewer")
    with pytest.raises(ValueError, match="only pending"):
        decide_alias(item, ReviewStatus.REJECTED, "reviewer-2")

def test_decision_requires_reviewer():
    with pytest.raises(ValueError, match="reviewer"):
        AliasProposal(alias="GCP", canonical_name="Google Cloud Platform",
                      kind="Technology", source_record_ids=("slack:1",),
                      status=ReviewStatus.APPROVED)

def test_duplicate_or_empty_source_ids_are_rejected():
    with pytest.raises(ValidationError):
        AliasProposal(alias="GCP", canonical_name="Google Cloud Platform",
                      kind="Technology", source_record_ids=("slack:1", "slack:1"))


def test_normalization_rejects_empty_and_non_string_values():
    with pytest.raises(ValueError, match="1 to 256"):
        normalize_alias("   ")
    with pytest.raises(ValueError, match="string"):
        normalize_alias(None)


def test_source_record_ids_must_match_canonical_id_format():
    with pytest.raises(ValidationError, match="valid, non-empty and unique"):
        AliasProposal(
            alias="GCP",
            canonical_name="Google Cloud Platform",
            kind="Technology",
            source_record_ids=("Slack Message 1",),
        )


def test_alias_review_is_immutable_and_preserves_provenance():
    pending = proposal()
    approved = decide_alias(pending, ReviewStatus.APPROVED, "reviewer-1", "Verified.")
    assert pending.status == ReviewStatus.PENDING
    assert approved.status == ReviewStatus.APPROVED
    assert approved.source_record_ids == pending.source_record_ids
    assert approved.reviewer == "reviewer-1"


def test_normalization_is_nfc_after_casefold_and_idempotent():
    import unicodedata

    # U+0130 casefolds to a base character plus a combining dot.
    value = "\u0130"
    normalized = normalize_alias(value)
    assert normalized == unicodedata.normalize("NFC", value.casefold())
    assert normalize_alias(normalized) == normalized


def test_composed_and_decomposed_unicode_aliases_match():
    composed = "\u00c9quipe"
    decomposed = "E\u0301quipe"
    assert normalize_alias(composed) == normalize_alias(decomposed)


def test_same_alias_can_resolve_independently_by_entity_kind():
    technology = decide_alias(
        proposal(alias="Atlas", canonical="Atlas Platform", kind="Technology"),
        ReviewStatus.APPROVED, "reviewer-tech",
    )
    person = decide_alias(
        proposal(alias="Atlas", canonical="Atlas Rivera", kind="Person"),
        ReviewStatus.APPROVED, "reviewer-person",
    )

    assert resolve_entity_name("Atlas", "Technology", [technology, person]) == (
        entity_id(Entity(name="Atlas Platform", kind="Technology"))
    )
    assert resolve_entity_name("Atlas", "Person", [technology, person]) == (
        entity_id(Entity(name="Atlas Rivera", kind="Person"))
    )


def test_alias_cannot_overwrite_an_existing_canonical_name():
    first = decide_alias(proposal(), ReviewStatus.APPROVED, "reviewer-1")
    second = decide_alias(
        proposal(alias="Google Cloud Platform", canonical="Google Cloud Provider"),
        ReviewStatus.APPROVED, "reviewer-2",
    )
    with pytest.raises(ValueError, match="conflicting approved aliases"):
        build_alias_index([first, second])
