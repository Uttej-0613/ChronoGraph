# Day 18 — Source-linked investigation workspace

## Goal

Connect the existing Day 14 investigation endpoint to the Next.js interface
without bypassing the backend's deterministic routing, bounded retrieval or
evidence contract.

## Implemented

- Added a browser-facing `POST /api/investigations` route handler that proxies
  only to the fixed local FastAPI origin
  `http://127.0.0.1:8000/api/v1/investigations`.
- Validate the question length, source filter, entity ID format, timezone-aware
  date window, result limit and traversal depth before forwarding.
- Reject arbitrary upstream URLs; clients cannot turn the proxy into an
  open-proxy or SSRF primitive.
- Added an investigation workspace to the evidence explorer with question,
  source, entity ID and optional date-window controls.
- Display the selected deterministic query type, explanation, source-linked
  evidence quotes, verification labels, coverage gaps and truncation warning.
- Keep the distinction between evidence and conclusions visible: the backend
  currently returns no generated claims, and the UI does not fabricate them.
- Bound the UI request to 25 results and path depth 3; the backend retains its
  own stricter validation and hard limits.

## Local run

Start the backend in one terminal:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Start the frontend in another terminal:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:3000`. The investigation panel appears below the
existing lexical evidence explorer.

The local datetime controls are converted to ISO timestamps before submission.
The server validates timezone-aware timestamps again. Temporal graph and path
routes require a configured, reachable Neo4j instance; lexical evidence search
uses the repository's fixture dataset.

## Request and response boundaries

The browser sends JSON to the same-origin Next.js route. That route validates
input and forwards a bounded request to FastAPI. The backend remains the source
of truth for deterministic query routing, graph access and evidence validation.

The UI shows `evidence_id`, `source_record_id`, source URI, exact quote and
verification status. Coverage gaps are displayed separately. A zero-evidence
result is not represented as proof that an event did not occur.

## Limitations

- This is an investigation interface, not a conversational answer generator.
  `claims` remain empty until a separately evaluated synthesis layer exists.
- The investigation endpoint is not authenticated or tenant-aware. Do not
  expose this research prototype to untrusted networks as a production service.
- The proxy assumes FastAPI is reachable at localhost port 8000; configurable
  deployment origins and service authentication are not implemented here.
- External Slack, GitHub and Jira workspace ingestion is not proven by this UI.
- Graph investigations need Neo4j configuration and data. A successful lexical
  fixture search does not prove graph retrieval is operational.
- The interface displays source URIs supplied by backend records. Production
  deployments must enforce source-level permissions before exposing evidence.

## Verification

```powershell
cd frontend
npm run build
```

The frontend build verifies type-checking and production compilation. Run the
backend suite separately from `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
