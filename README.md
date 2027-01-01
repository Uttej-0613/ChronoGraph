# ChronoGraph

**Temporal GraphRAG for Enterprise Forensics** — an evidence-first system for exploring the people, decisions, technologies, and chronology behind enterprise architecture changes.

> **Status: Day 18 source-linked investigation workspace.** ChronoGraph now exposes a unified FastAPI investigation endpoint that routes requests to lexical evidence search, bounded temporal graph retrieval or multi-hop investigation paths. Results retain source IDs, URIs, exact quotes and verification status. Narrative answer synthesis, live model verification and graph/timeline UI remain pending.

## Mid-project review

The Day 14 review dashboard is available at **[`/review`](frontend/app/review/page.tsx)** when the frontend is running. It summarizes implemented, in-progress and pending work based on the current `Uttej` branch. The detailed evidence audit and next-11-day roadmap are documented in [docs/mid-project-review.md](docs/mid-project-review.md).


## Day 16 capabilities

- Durable SQLite-backed storage for pending entity-alias proposals, including entity kind and source-record provenance.
- Atomic review decisions with an append-only audit event written in the same transaction.
- Status-filtered review queue reads, indexed lookup, and a conditional update that prevents a proposal from being decided twice.
- File-backed SQLite is required for durability; the API-key-protected review routes are now available; per-user identity, tenant isolation, a multi-instance database, frontend integration and Neo4j graph promotion remain future work.
- See [Day 16 instructions](docs/day16.md).

## Day 18 capabilities

- Added a same-origin Next.js proxy for the existing FastAPI investigation endpoint, with bounded input validation and a fixed upstream origin.
- Added an investigation workspace with question, source, entity and date-window controls.
- Display source-linked evidence quotes, verification labels, coverage gaps and possible-truncation warnings; no unsupported narrative claims are generated.
- See [Day 18 instructions](docs/day18.md). The investigation endpoint is still unauthenticated and not tenant-aware; Neo4j-backed queries require a configured graph.

## Day 17 capabilities

- Added API-key-protected routes to create and list alias proposals, approve or reject them, and inspect audit history.
- Every route requires `X-Review-API-Key` and `X-Reviewer-ID`; the API fails closed when `CHRONOGRAPH_REVIEW_API_KEY` is missing.
- Configure `CHRONOGRAPH_ALIAS_DB_PATH` for the SQLite file location. See [Day 17 instructions](docs/day17.md).
- The reviewer header is caller-supplied and is not proof of an individual identity; production SSO/RBAC and tenant isolation remain pending.

## Why ChronoGraph?

Vector retrieval finds semantically relevant fragments, but temporal and relational questions also require explicit evidence, ordering, identities, and links between decisions and implementation. ChronoGraph ingests Slack, GitHub, and Jira history; extracts evidence-backed graph relationships; stores them in Neo4j; and supports bounded, source-linked temporal graph retrieval and investigation paths.

## Day 1 capabilities

- Typed, source-agnostic `SourceRecord` schema with UTC-aware timestamps and stable source IDs.
- Five **fictional** multi-source records for safe development.
- `GET /health`, `GET /api/v1/records`, and `GET /api/v1/records/{record_id}`.
- Automated API and schema tests; no external infrastructure or API keys needed.

## Day 2 capabilities

- Offline Slack, GitHub PR and Jira JSON export adapters.
- Stable namespaced IDs, batch deduplication, invalid-row reporting and chronological normalization.
- CLI and synthetic source exports. See [Day 2 instructions](docs/day2.md).
- Live API access and persistent ingestion are not implemented yet.

## Day 3 capabilities

- Read-only Slack history client with cursor pagination, bounded retries and permalink retrieval.
- Offline mock mode and injected-transport regression tests.
- Live workspace access requires authorized credentials and has not been verified. See [Day 3 instructions](docs/day3.md).

## Day 4 capabilities

- Authenticated GitHub PR and Jira Cloud issue collection with bounded pagination and retry handling.
- Jira rich-text extraction and regression tests using simulated HTTP responses.
- See [Day 4 instructions](docs/day4.md). Live credentials and API verification remain pending.

## Day 5 capabilities

- Daily Airflow DAG with three independent ingestion tasks and an atomic merged snapshot.
- Offline runner, failure protection, and dedicated orchestration tests.
- See [Day 5 instructions](docs/day5.md) for Windows and WSL2 setup.

## Day 6 capabilities

- Typed evidence-bound candidate extraction with LlamaIndex/Ollama and an offline-testable validation boundary.
- Snapshot-to-candidates CLI, atomic publication and provenance checks.
- See [Day 6 instructions](docs/day6.md). Live model quality is not yet verified.

## Day 7 capabilities

- Next.js, TypeScript and Tailwind evidence explorer with source filters and chronological lexical search.
- Same-origin API proxy, error handling and frontend build CI.
- See [Day 7 instructions](docs/day7.md) for the two-terminal local setup.

## Day 8 capabilities

- Local Neo4j Community container with loopback-only ports, bounded heap/cache and persistent data volume.
- Environment-based driver configuration and a read-only connectivity diagnostic.
- Unit tests and a real Neo4j container smoke job in CI. See [Day 8 instructions](docs/day8.md).

## Day 9 capabilities

- Typed temporal graph observation contract with deterministic entity and relationship identities.
- Source-linked candidate validation and UTC timestamps; graph assertions remain unverified.
- Idempotent Neo4j constraints and temporal indexes; see [Day 9 instructions](docs/day9.md).

## Day 10 capabilities

- Transactional graph importer with provenance validation, idempotent upserts, UTC datetime properties and first/last observation times.
- Source conflict detection and full-batch rollback; see [Day 10 instructions](docs/day10.md).

## Day 11 capabilities

- Fixed, application-owned Cypher for chronological relationship retrieval; callers cannot submit Cypher text.
- Inclusive-start/exclusive-end UTC filters, optional entity/source filters and a 500-result hard cap.
- Explicit Neo4j READ session, parameterized values, exact evidence and source provenance in every result.
- Unit tests run without Neo4j. See [Day 11 instructions](docs/day11.md).

## Day 12 capabilities

- Bounded multi-hop traversal from a validated entity ID, with a hard maximum depth of five.
- Cycle protection, chronological event ordering, stable path deduplication and a 100-path result cap.
- Every path edge is joined to its original `SourceRecord` and retains its evidence quote, source URI and verification status.
- Fixed parameterized Cypher and an explicit Neo4j READ transaction; no LLM-generated query text.
- Mocked-driver tests do not require Neo4j. See [Day 12 instructions](docs/day12.md).
- This is a service-layer capability; a public HTTP route and graph visualization are not yet implemented.

## Day 13 capabilities

- Deterministic routing to lexical evidence search, temporal event retrieval or bounded multi-hop investigation paths.
- Stable entity IDs are required for path queries; unsupported questions fall back to lexical evidence search.
- Strict answer contracts require each claim to cite known evidence IDs with source-record IDs, source URIs, exact quotes and verification status.
- Explicit coverage gaps are represented separately; citations do not imply semantic truth.
- No user-supplied Cypher, LLM-generated database queries or natural-language date inference. See [Day 13 instructions](docs/day13.md).
- Query routing is a service layer; the public investigation API and natural-language answer synthesis remain pending.

## Day 14 capabilities

- Added `POST /api/v1/investigations` as the orchestration boundary for the Day 13 query router.
- Routes requests to fixture-backed lexical evidence search, bounded Neo4j temporal events or bounded multi-hop paths.
- Validates question length, entity IDs, timezone-aware date windows, source filters, result limits and traversal depth.
- Returns structured results with stable evidence IDs, source-record IDs, source URIs, exact quotes, verification status and coverage gaps.
- Uses read-only graph services; no caller-provided Cypher or generated narrative claims.
- Graph configuration/connectivity failures return a generic 503 response. See [Day 14 instructions](docs/day14.md).
- Graph routes require configured Neo4j. The lexical route uses synthetic local fixtures; live source ingestion and narrative answer synthesis remain separate work.

## Day 15 capabilities

- Added a typed, kind-scoped alias proposal and review model with pending, approved and rejected states.
- Unicode-normalized alias lookup only uses explicitly approved mappings; pending and rejected candidates never resolve identities.
- Conflicting approved mappings fail closed. No fuzzy matching, automatic identity merges or graph rewrites are performed.
- Review decisions require a reviewer identity and retain source-record references. The current review layer is in-memory and is not yet a persisted or authenticated workflow.
- See [Day 15 instructions](docs/day15.md) for scope, safety boundaries and tests.

## Quick start

Requires Python 3.12+.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Visit `http://127.0.0.1:8000/docs`. To test, run ` .\.venv\Scripts\python.exe -m pytest -q` in the backend directory.

## Four-week internship roadmap

| Week | Engineering | UI / AI |
| --- | --- | --- |
| 1 | Mock-source ingestion, Airflow, LlamaIndex/local LLM extraction | Next.js/Tailwind evidence explorer |
| 2 | Neo4j timestamped graph and Cypher audits | Evidence explorer and temporal retrieval |
| Mid-review | Extraction accuracy and graph audit | Review dashboard and evidence explorer |
| 3 | Query routing, evidence contracts and read-only graph retrieval | Evidence-linked investigation results |
| 4 | Community summarization, conversational context | Refinement and final review |

**Important:** sample records are synthetic, not actual Infotact history. See [architecture](docs/architecture.md) and [Day 1 instructions](docs/day1.md).
