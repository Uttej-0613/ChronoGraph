"""Day 1 read-only fixture store; replace with ingestion persistence later."""

import json
from functools import lru_cache
from pathlib import Path

from .schemas import SourceRecord

FIXTURE_PATH = Path(__file__).resolve().parents[2] / "data" / "samples" / "enterprise_history.json"


@lru_cache(maxsize=1)
def load_records() -> tuple[SourceRecord, ...]:
    raw = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    records = tuple(SourceRecord.model_validate(item) for item in raw)
    ids = [record.id for record in records]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate source record IDs")
    return tuple(sorted(records, key=lambda r: (r.occurred_at, r.id)))
