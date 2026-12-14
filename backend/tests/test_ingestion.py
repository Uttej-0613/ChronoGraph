from datetime import datetime, timezone

import pytest

from app.ingestion import ingest, stable_id
from app.schemas import SourceType

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)
SLACK = {"ts": "1678438800.123456", "user": "U001", "text": "Evaluate GCP",
         "permalink": "synthetic://slack/001"}
GITHUB = {"number": 42, "created_at": "2023-04-04T11:15:00Z",
          "user": {"login": "asha"}, "body": "Pilot only", "title": "Pilot",
          "html_url": "synthetic://github/42"}
JIRA = {"key": "PLAT-101", "self": "synthetic://jira/101",
        "fields": {"created": "2023-03-21T15:00:00Z", "reporter": {"accountId": "maya"},
                   "description": "Evaluate pilot", "summary": "Migration plan"}}


@pytest.mark.parametrize("source,row,author", [
    (SourceType.SLACK, SLACK, "U001"),
    (SourceType.GITHUB, GITHUB, "asha"),
    (SourceType.JIRA, JIRA, "maya"),
])
def test_normalizes_sources(source, row, author):
    result = ingest(source, "demo", [row], NOW)
    assert not result.rejected
    record = result.records[0]
    assert record.author == author
    assert record.source_type == source
    assert record.occurred_at.tzinfo == timezone.utc
    assert record.ingested_at == NOW
    assert record.source_uri.startswith("synthetic://")


def test_duplicate_and_conflict():
    result = ingest(SourceType.SLACK, "demo", [SLACK, SLACK, dict(SLACK, text="different")], NOW)
    assert len(result.records) == 1
    assert result.duplicates == 1
    assert result.rejected[0].index == 2


def test_invalid_rows_do_not_stop_batch():
    result = ingest(SourceType.SLACK, "demo", [None, {}, dict(SLACK, ts="NaN"), SLACK], NOW)
    assert len(result.records) == 1
    assert [r.index for r in result.rejected] == [0, 1, 2]


def test_stable_ids_are_namespaced():
    assert stable_id(SourceType.GITHUB, "a/repo", "42") == stable_id(SourceType.GITHUB, "a/repo", "42")
    assert stable_id(SourceType.GITHUB, "a/repo", "42") != stable_id(SourceType.GITHUB, "b/repo", "42")


def test_chronological_order():
    earlier = dict(SLACK, ts="1670000000")
    result = ingest(SourceType.SLACK, "demo", [SLACK, earlier], NOW)
    assert result.records[0].occurred_at < result.records[1].occurred_at


def test_reject_naive_event_time():
    result = ingest(SourceType.GITHUB, "demo", [dict(GITHUB, created_at="2023-04-04T11:15:00")], NOW)
    assert not result.records
    assert len(result.rejected) == 1


def test_reject_naive_ingestion_time():
    with pytest.raises(ValueError):
        ingest(SourceType.SLACK, "demo", [SLACK], datetime(2026, 12, 14))
