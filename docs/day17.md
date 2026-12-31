# Day 17 — Protected alias review API

## Goal

Expose the Day 16 durable alias-review workflow through bounded FastAPI routes,
while refusing review operations unless an API key is configured and supplied.

## Implemented

- Added `backend/app/alias_review_api.py` and registered its router in the
  application entry point.
- Added proposal creation, status-filtered listing, approve/reject decisions
  and per-proposal audit-history endpoints.
- Require `X-Review-API-Key` and `X-Reviewer-ID` on every alias-review route.
- Compare the configured API key using `hmac.compare_digest`.
- Fail closed with HTTP 503 if `CHRONOGRAPH_REVIEW_API_KEY` is not configured.
- Store location is configurable with `CHRONOGRAPH_ALIAS_DB_PATH`; the default
  is `data/alias-reviews.sqlite3`.
- Bound list results to 1–100 items and validate request bodies with strict
  Pydantic models.
- Translate unknown proposals to 404, repeated decisions to 409 and invalid
  request bodies to 422.
- Added API tests for authorization, create/list/decide/audit lifecycle,
  duplicate decisions, missing records, missing configuration and extra fields.

## API examples

Set server environment variables before starting the backend:

```powershell
$env:CHRONOGRAPH_REVIEW_API_KEY = "replace-with-a-long-random-secret"
$env:CHRONOGRAPH_ALIAS_DB_PATH = "data/alias-reviews.sqlite3"
```

Create a proposal:

```http
POST /api/v1/alias-reviews
X-Review-API-Key: <configured-secret>
X-Reviewer-ID: <reviewer-identifier>
Content-Type: application/json

{
  "alias": "GCP",
  "canonical_name": "Google Cloud Platform",
  "kind": "Technology",
  "source_record_ids": ["slack:123", "github:456"]
}
```

List pending proposals:

```http
GET /api/v1/alias-reviews?status=pending&limit=50
```

Approve or reject:

```http
POST /api/v1/alias-reviews/<proposal_id>/decision

{
  "status": "approved",
  "note": "Evidence confirms the alias."
}
```

Read audit history:

```http
GET /api/v1/alias-reviews/<proposal_id>/audit
```

All requests above require both review headers.

## Security and production limitations

- This is a shared API-key gate, not a complete identity provider. The
  `X-Reviewer-ID` value is caller-supplied and is not cryptographically bound
  to an individual account. Do not treat it as proof of reviewer identity.
- Use TLS and keep the API key in server-side secret storage. Never expose it
  in browser JavaScript, source control or client bundles.
- The current shared key does not provide per-reviewer roles, revocation,
  tenant isolation, rate limiting or a full authorization policy.
- The SQLite store is intended for a single-node deployment. Multi-instance
  production requires a shared transactional database and migration strategy.
- These endpoints do not modify Neo4j graph identities. Approved aliases remain
  review decisions, not automatic graph merges.
- The API is not wired to the frontend review dashboard yet.

## Verification

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_alias_review_api.py tests/test_alias_store.py tests/test_entity_resolution.py -v
.\.venv\Scripts\python.exe -m pytest -q
```
