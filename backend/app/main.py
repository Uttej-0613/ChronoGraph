"""Minimal evidence API: no graph extraction or LLM calls on Day 1."""

from fastapi import FastAPI, HTTPException, Query

from .schemas import RecordList, SourceRecord, SourceType
from .storage import load_records

app = FastAPI(title="ChronoGraph API", version="0.1.0", description="Temporal GraphRAG research prototype")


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
