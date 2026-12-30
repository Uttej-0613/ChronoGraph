import pytest

from app.alias_store import SQLiteAliasStore
from app.entity_resolution import AliasProposal, ReviewStatus


def make_proposal(alias="GCP"):
    return AliasProposal(
        alias=alias,
        canonical_name="Google Cloud Platform",
        kind="Technology",
        source_record_ids=("slack:1", "github:2"),
    )


def test_pending_proposal_survives_store_recreation(tmp_path):
    database = tmp_path / "reviews.sqlite3"
    first_store = SQLiteAliasStore(database)
    proposal_id = first_store.create(make_proposal())

    reopened_store = SQLiteAliasStore(database)
    restored = reopened_store.get(proposal_id)

    assert restored is not None
    assert restored.alias == "GCP"
    assert restored.status == ReviewStatus.PENDING
    assert restored.source_record_ids == ("slack:1", "github:2")


def test_decision_and_audit_event_are_persisted_together(tmp_path):
    store = SQLiteAliasStore(tmp_path / "reviews.sqlite3")
    proposal_id = store.create(make_proposal())

    reviewed = store.decide(
        proposal_id, ReviewStatus.APPROVED, "reviewer-1", "Evidence matches."
    )

    assert reviewed.status == ReviewStatus.APPROVED
    assert store.get(proposal_id) == reviewed
    events = store.audit_events(proposal_id)
    assert len(events) == 1
    assert events[0]["previous_status"] == ReviewStatus.PENDING.value
    assert events[0]["new_status"] == ReviewStatus.APPROVED.value
    assert events[0]["reviewer"] == "reviewer-1"
    assert events[0]["review_note"] == "Evidence matches."


def test_second_decision_is_rejected_without_overwriting_first(tmp_path):
    store = SQLiteAliasStore(tmp_path / "reviews.sqlite3")
    proposal_id = store.create(make_proposal())
    store.decide(proposal_id, ReviewStatus.APPROVED, "reviewer-1")

    with pytest.raises(ValueError, match="only pending"):
        store.decide(proposal_id, ReviewStatus.REJECTED, "reviewer-2")

    assert store.get(proposal_id).status == ReviewStatus.APPROVED
    assert len(store.audit_events(proposal_id)) == 1


def test_unknown_proposal_raises_key_error(tmp_path):
    store = SQLiteAliasStore(tmp_path / "reviews.sqlite3")

    with pytest.raises(KeyError, match="unknown alias proposal"):
        store.decide("missing-proposal", ReviewStatus.APPROVED, "reviewer-1")


def test_list_can_filter_pending_and_reviewed_proposals(tmp_path):
    store = SQLiteAliasStore(tmp_path / "reviews.sqlite3")
    pending_id = store.create(make_proposal("GCP"))
    reviewed_id = store.create(make_proposal("Google Cloud"))
    store.decide(reviewed_id, ReviewStatus.REJECTED, "reviewer-1")

    assert [item.alias for item in store.list(ReviewStatus.PENDING)] == ["GCP"]
    assert [item.alias for item in store.list(ReviewStatus.REJECTED)] == [
        "Google Cloud"
    ]
    assert len(store.list()) == 2
    assert store.get(pending_id).status == ReviewStatus.PENDING


def test_only_pending_proposals_can_be_created(tmp_path):
    store = SQLiteAliasStore(tmp_path / "reviews.sqlite3")
    reviewed = make_proposal().model_copy(
        update={"status": ReviewStatus.APPROVED, "reviewer": "reviewer-1"}
    )

    with pytest.raises(ValueError, match="only pending"):
        store.create(reviewed)


def test_in_memory_database_is_rejected_to_preserve_durability_contract():
    with pytest.raises(ValueError, match="file-backed database"):
        SQLiteAliasStore(":memory:")
