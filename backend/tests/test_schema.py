from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas import SourceRecord
from app.storage import load_records


@pytest.fixture
def valid_record() -> dict:
    return {
        "id": "slack:test:01",
        "source_type": "slack",
        "source_uri": "synthetic://slack/test/01",
        "author": "Ada",
        "title": "Architectural discussion",
        "content": "Consider a gradual migration.",
        "occurred_at": "2023-03-01T12:00:00+05:30",
        "ingested_at": "2023-03-02T00:00:00Z",
    }


def test_timestamp_normalizes_to_utc(valid_record: dict) -> None:
    record = SourceRecord.model_validate(valid_record)
    assert record.occurred_at == datetime(2023, 3, 1, 6, 30, tzinfo=timezone.utc)


def test_rejects_naive_timestamp(valid_record: dict) -> None:
    valid_record["occurred_at"] = "2023-03-01T12:00:00"
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(valid_record)


def test_rejects_unknown_fields(valid_record: dict) -> None:
    valid_record["invented_fact"] = "hallucination"
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(valid_record)


def test_ids_unique_in_fixture() -> None:
    records = load_records()
    assert len(records) == len({r.id for r in records})
