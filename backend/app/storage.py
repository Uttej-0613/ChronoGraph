"""Read-only validated evidence storage: fixtures or explicit atomic ingestion snapshot."""
import json
import os
from functools import lru_cache
from pathlib import Path
from collections import Counter
from .schemas import SourceRecord, SourceType

FIXTURE_PATH = Path(__file__).resolve().parents[2] / "data" / "samples" / "enterprise_history.json"
MAX_SNAPSHOT_BYTES = 32 * 1024 * 1024
MAX_RECORDS = 10_000

class EvidenceUnavailable(RuntimeError):
    """Configured evidence cannot be read; never silently substitute fixtures."""

def _read_bounded(path: Path):
    with path.open("rb") as stream:
        data = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(data) > MAX_SNAPSHOT_BYTES:
        raise ValueError("evidence file exceeds configured bound")
    return json.loads(data.decode("utf-8"))

def _records(raw: object) -> tuple[SourceRecord, ...]:
    if not isinstance(raw, list) or len(raw) > MAX_RECORDS:
        raise ValueError("invalid record list")
    records = tuple(SourceRecord.model_validate(item) for item in raw)
    if len({r.id for r in records}) != len(records):
        raise ValueError("duplicate source record IDs")
    return tuple(sorted(records, key=lambda r: (r.occurred_at, r.id)))

@lru_cache(maxsize=1)
def _load_fixture() -> tuple[SourceRecord, ...]:
    return _records(_read_bounded(FIXTURE_PATH))

def load_snapshot(path: Path) -> tuple[SourceRecord, ...]:
    """Read one bounded, validated Day 5 atomic snapshot; independent of environment."""
    raw = _read_bounded(path)
    if not isinstance(raw, dict) or set(raw) != {"counts", "duplicates", "records"}:
        raise ValueError("invalid snapshot contract")
    if type(raw["duplicates"]) is not int or raw["duplicates"] < 0:
        raise ValueError("invalid duplicate count")
    counts = raw["counts"]
    if not isinstance(counts, dict) or set(counts) != {s.value for s in SourceType}:
        raise ValueError("invalid source counts")
    if any(type(x) is not int or x < 0 for x in counts.values()):
        raise ValueError("invalid source count values")
    records = _records(raw["records"])
    observed = Counter(r.source_type.value for r in records)
    if counts != {s.value: observed[s.value] for s in SourceType}:
        raise ValueError("snapshot count mismatch")
    return records

def load_records() -> tuple[SourceRecord, ...]:
    """No caller-supplied paths. Read explicit local operator setting on each call."""
    configured = os.environ.get("CHRONOGRAPH_SNAPSHOT_PATH")
    try:
        if configured is None:
            return _load_fixture()
        if not configured.strip():
            raise ValueError("snapshot path is empty")
        return load_snapshot(Path(configured).expanduser())
    except (ValueError, OSError) as exc:
        raise EvidenceUnavailable("Evidence store unavailable. Verify the configured snapshot.") from exc
