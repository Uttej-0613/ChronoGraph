# Day 16 — Durable alias review queue and audit trail

## Goal

Move the Day 15 alias-review domain from process memory into a small durable
persistence boundary. A review decision must survive process restarts and must
be recorded with its reviewer and decision note.

## Implemented

- Added `SQLiteAliasStore` using Python's standard-library `sqlite3`; no new
  runtime dependency is required.
- Persisted pending alias proposals with source-record provenance, entity kind,
  canonical name and review status.
- Added ordered listing and optional status filtering.
- Added atomic review decisions using `BEGIN IMMEDIATE` and a conditional
  pending-state update. A proposal cannot be approved and rejected by two
  competing operations.
- Persisted an append-only review event in the same transaction as the state
  change. A failed decision cannot leave an audit event without its decision,
  or a decision without its audit event.
- Added indexes for status/creation-time queue reads and per-proposal audit
  history.
- Required a file-backed database. A normal SQLite `:memory:` connection is
  isolated per connection and would violate the store's durability contract.

## Minimal usage

```python
from app.alias_store import SQLiteAliasStore
from app.entity_resolution import AliasProposal, ReviewStatus

store = SQLiteAliasStore("data/alias-reviews.sqlite3")
proposal_id = store.create(AliasProposal(
    alias="GCP",
    canonical_name="Google Cloud Platform",
    kind="Technology",
    source_record_ids=("slack:1", "github:2"),
))
reviewed = store.decide(
    proposal_id, ReviewStatus.APPROVED, "reviewer-1", "Evidence matches."
)
events = store.audit_events(proposal_id)
```

## Boundaries and limitations

- This is a persistence/service layer, not a FastAPI endpoint or connected UI.
- Reviewer strings are recorded but are not authenticated identities. Production
  use requires authentication, authorization and tenant-scoped access controls.
- SQLite is suitable for local development and a single-node workflow. A
  multi-instance deployment should use a shared transactional database such as
  PostgreSQL and define migration/backup procedures.
- Audit events are append-only through this API, but database administrators
  can still modify the SQLite file directly.
- Decisions do not rewrite Neo4j nodes or relationships. Graph promotion remains
  a separately reviewed migration step.
- The store does not expose original source content; provenance IDs do not grant
  access to source records.

## Verification

Run the focused tests and then the full backend suite:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_alias_store.py tests/test_entity_resolution.py -v
.\.venv\Scripts\python.exe -m pytest -q
```
