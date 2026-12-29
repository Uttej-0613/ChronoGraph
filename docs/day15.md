# Day 15 — Human-reviewed entity alias resolution

## Goal

Introduce a conservative identity-resolution boundary for cross-source entity
names without silently merging people, technologies, decisions or other graph
entities.

## Implemented

- Unicode NFC, case-folded, whitespace-normalized alias keys; punctuation is
  deliberately retained to avoid aggressive normalization collisions.
- Typed alias proposals scoped by the existing entity kind and linked to one
  or more source-record IDs.
- Explicit pending, approved and rejected states. A reviewer identity is
  mandatory for a decision.
- Only approved proposals contribute to an alias index. Pending and rejected
  candidates do not change identity lookup.
- Conflicting approved mappings fail closed and require manual reconciliation.
- Canonical IDs use the existing provisional name-based entity ID function.

## Safety and limitations

- No fuzzy matching and no automatic merge: similar names are not proof of
  identity.
- This is an in-memory domain/service layer, not a persisted review queue or
  authenticated review API. Decisions are not durable across process restarts.
- Existing Neo4j entities and relationships are not rewritten. Canonical IDs
  remain provisional and do not establish real-world identity.
- Source-record IDs are provenance references; authorization to view the
  original source is not implemented by this module.
- A production review system still needs authenticated reviewer roles, audit
  storage, tenant boundaries, concurrency control and a graph migration plan.

## Verification

Run:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_entity_resolution.py -v
.\.venv\Scripts\python.exe -m pytest -q
```
