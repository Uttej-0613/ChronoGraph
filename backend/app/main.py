"""Evidence and investigation API entry point."""
from fastapi import FastAPI, HTTPException, Query

from .schemas import RecordList, SourceRecord, SourceType
from .storage import load_records
from .investigation_api import router as investigation_router
from .alias_review_api import router as alias_review_router

app = FastAPI(
    title="ChronoGraph API",
    version="0.2.0",
    description="Evidence-first temporal investigation API",
)
app.include_router(investigation_router)
app.include_router(alias_review_router)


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
def search_evidence(
    q: str = Query(min_length=1, max_length=500),
    source_type: SourceType | None = None,
) -> RecordList:
    from .search import search_records
    items = search_records(load_records(), q, source_type)
    return RecordList(items=items, count=len(items))
