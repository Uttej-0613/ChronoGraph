"""Normalize source exports without network access or invented evidence."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from typing import Any

from pydantic import BaseModel, ValidationError

from .schemas import SourceRecord, SourceType


class RejectedRecord(BaseModel):
    index: int
    reason: str


class IngestionResult(BaseModel):
    records: list[SourceRecord]
    rejected: list[RejectedRecord]
    duplicates: int


def stable_id(source: SourceType, namespace: str, external_id: str) -> str:
    if not namespace.strip() or not external_id.strip():
        raise ValueError("namespace and external ID are required")
    import json
    key = json.dumps([namespace, external_id], ensure_ascii=False)
    return f"{source.value}:{sha256(key.encode()).hexdigest()}"


def required(raw: dict, key: str) -> str:
    value = raw[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a nonempty string")
    return value.strip()


def normalize(source: SourceType, raw: dict[str, Any], namespace: str,
              ingested_at: datetime) -> SourceRecord:
    if not isinstance(raw, dict):
        raise ValueError("record must be an object")
    if source == SourceType.SLACK:
        external_id = required(raw, "ts")
        try:
            seconds = Decimal(external_id)
            if not seconds.is_finite() or seconds < 0:
                raise ValueError("invalid Slack timestamp")
            occurred = datetime.fromtimestamp(float(seconds), timezone.utc)
        except (InvalidOperation, OverflowError, OSError) as exc:
            raise ValueError("invalid Slack timestamp") from exc
        author = required(raw, "user")
        content = required(raw, "text")
        title = "Slack message"
        uri = required(raw, "permalink")
    elif source == SourceType.GITHUB:
        number = raw["number"]
        if type(number) is not int or number <= 0:
            raise ValueError("PR number must be a positive integer")
        external_id = str(number)
        occurred = required(raw, "created_at")
        author = required(raw["user"], "login")
        content = required(raw, "body")
        title = required(raw, "title")
        uri = required(raw, "html_url")
    elif source == SourceType.JIRA:
        external_id = required(raw, "key")
        fields = raw["fields"]
        occurred = required(fields, "created")
        author = required(fields["reporter"], "accountId")
        content = required(fields, "description")
        title = required(fields, "summary")
        uri = required(raw, "self")
    else:
        raise ValueError("unsupported source")
    return SourceRecord(id=stable_id(source, namespace, external_id),
                        source_type=source, source_uri=uri, author=author,
                        title=title, content=content, occurred_at=occurred,
                        ingested_at=ingested_at)


def ingest(source: SourceType, namespace: str, rows: list[Any],
           ingested_at: datetime | None = None) -> IngestionResult:
    now = ingested_at if ingested_at is not None else datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("ingestion timestamp must include timezone")
    records: dict[str, SourceRecord] = {}
    rejected = []
    duplicates = 0
    for index, row in enumerate(rows):
        try:
            record = normalize(source, row, namespace, now)
            previous = records.get(record.id)
            if previous is not None:
                if previous != record:
                    raise ValueError("conflicting records with same source ID")
                duplicates += 1
                continue
            records[record.id] = record
        except (KeyError, TypeError, ValueError, ValidationError, AttributeError) as exc:
            # Do not expose raw evidence or credentials in rejection reports.
            rejected.append(RejectedRecord(index=index, reason=type(exc).__name__))
    return IngestionResult(records=sorted(records.values(), key=lambda r: (r.occurred_at, r.id)),
                           rejected=rejected, duplicates=duplicates)
