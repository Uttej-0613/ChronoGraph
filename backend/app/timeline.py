"""Bounded, deterministic temporal evidence retrieval, not inferred causality."""
from datetime import datetime
from typing import Sequence
from .schemas import SourceRecord, SourceType
from .search import search_records

def timeline(records: Sequence[SourceRecord], query: str, *,
             start: datetime | None = None, end: datetime | None = None,
             author: str | None = None, source: SourceType | None = None,
             limit: int = 20, expand_authors: bool = False) -> dict:
    for value in (start, end):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Time bounds must include a timezone")
    if start is not None and end is not None and start > end:
        raise ValueError("start must not be after end")
    if not 1 <= limit <= 20:
        raise ValueError("limit must be between 1 and 20")
    eligible = [r for r in records if (start is None or r.occurred_at >= start)
                and (end is None or r.occurred_at <= end)
                and (author is None or r.author.casefold() == author.strip().casefold())
                and (source is None or r.source_type == source)]
    hits = search_records(eligible, query, limit=limit)
    seeds = {r.id for r in hits}
    if expand_authors and hits and len(hits) < limit:
        names = {r.author.casefold() for r in hits}
        related = sorted((r for r in eligible if r.id not in seeds and r.author.casefold() in names),
                         key=lambda r: (r.occurred_at, r.id), reverse=True)
        hits.extend(related[:limit - len(hits)])
    hits.sort(key=lambda r: (r.occurred_at, r.id))
    people = {}
    events, edges = [], []
    for record in hits:
        # Source author labels, not identity resolution or implied collaboration.
        key = record.author.casefold()
        people.setdefault(key, {"id": "author:" + key, "label": record.author, "kind": "author_label"})
        event = {"id": record.id, "label": record.title, "kind": "evidence",
                 "occurred_at": record.occurred_at.isoformat(), "source_uri": record.source_uri,
                 "selection": "direct_match" if record.id in seeds else "same_author_label"}
        events.append(event)
        edges.append({"source": people[key]["id"], "target": record.id, "kind": "AUTHORED",
                      "source_record_id": record.id, "source_uri": record.source_uri})
    return {"mode": "temporal_evidence_graph", "query": query, "count": len(hits),
            "items": hits, "nodes": list(people.values()) + events, "edges": edges,
            "note": "Edges represent recorded author labels only. Evidence does not establish causality or completed migration."}
