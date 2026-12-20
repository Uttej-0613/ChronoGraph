"""Minimal evidence API: no graph extraction or LLM calls on Day 1."""

from datetime import datetime

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from .schemas import RecordList, SourceRecord, SourceType
from .storage import EvidenceUnavailable, load_records

app = FastAPI(title="ChronoGraph API", version="0.1.0", description="Temporal GraphRAG research prototype")


@app.exception_handler(EvidenceUnavailable)
def handle_evidence_unavailable(request: Request, exc: EvidenceUnavailable):
    return JSONResponse(status_code=503, content={"detail": "Evidence store unavailable. Verify the configured snapshot."})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "chronograph-api"}


@app.get("/api/v1/records", response_model=RecordList)
def list_records(
    source_type: SourceType | None = None,
    limit: int = Query(default=50, ge=1, le=100),
) -> RecordList:
    records = load_records()
    filtered = [item for item in records if source_type is None or item.source_type == source_type]
    selected = filtered[:limit]
    return RecordList(items=selected, count=len(selected))


@app.get("/api/v1/records/{record_id}", response_model=SourceRecord)
def get_record(record_id: str) -> SourceRecord:
    for record in load_records():
        if record.id == record_id:
            return record
    raise HTTPException(status_code=404, detail="Source record not found")


@app.get("/api/v1/search", response_model=RecordList)
def search_evidence(q: str = Query(min_length=1, max_length=500),
                    source_type: SourceType | None = None) -> RecordList:
    from .search import search_records
    items = search_records(load_records(), q, source_type)
    return RecordList(items=items, count=len(items))



@app.get("/api/v1/timeline")
def temporal_evidence(q: str = Query(min_length=1, max_length=500),
                      start: datetime | None = None, end: datetime | None = None,
                      author: str | None = Query(default=None, max_length=256),
                      source_type: SourceType | None = None,
                      limit: int = Query(default=20, ge=1, le=20),
                      expand_authors: bool = False) -> dict:
    from .timeline import timeline
    try:
        return timeline(load_records(), q, start=start, end=end, author=author,
                        source=source_type, limit=limit, expand_authors=expand_authors)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
