"""Deterministic lexical retrieval; not an AI-generated answer."""
import re
from .schemas import SourceRecord, SourceType

STOP = set("a an the is was were did do does we they why what who when how to from in on of for and or with about me show tell".split())

def search_records(records: list[SourceRecord], query: str, source: SourceType | None = None, *, limit: int = 20) -> list[SourceRecord]:
    terms = set(re.findall(r"\w+", query.casefold())) - STOP
    if not terms:
        return []
    scored = []
    for record in records:
        if source is not None and record.source_type != source:
            continue
        words = set(re.findall(r"\w+", " ".join((record.title, record.author, record.content)).casefold()))
        score = len(terms & words)
        if score:
            scored.append((score, record))
    # Select by relevance, then present the selected evidence chronologically.
    scored.sort(key=lambda pair: (-pair[0], pair[1].occurred_at, pair[1].id))
    return sorted((record for _, record in scored[:limit]), key=lambda r: (r.occurred_at, r.id))

