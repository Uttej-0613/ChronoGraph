# Day 16 Mid-Project Review

## Scope and evidence

This review reflects the `Uttej` branch source tree, project documentation,
frontend routes, backend modules, Docker Compose configuration and CI workflow
definitions. Code presence is implementation evidence, not proof that a live
external integration has been operated successfully.

## Project summary

ChronoGraph is an evidence-first enterprise forensics research prototype. It
helps investigators reconstruct people, decisions, technologies and chronology
behind enterprise architecture changes using Slack, GitHub and Jira history.

## Implemented in the repository

- Typed source-record contracts, stable namespaced IDs, UTC timestamps,
  validation and deterministic offline normalization.
- Offline Slack, GitHub PR and Jira export adapters, duplicate detection and
  rejected-row reporting.
- Read-only connector clients with pagination and bounded retries. Live
  credentials and real workspace collection remain unverified.
- Airflow DAG with independent source tasks and atomic snapshot publication;
  current DAG is configured around synthetic export data.
- Evidence-bound LlamaIndex/Ollama extraction contract with strict typed
  candidates and exact evidence-quote validation. Live model quality is not
  measured.
- FastAPI health, records and lexical search endpoints.
- Next.js evidence explorer with source filters, example searches,
  chronological lexical results, loading and error states.
- Neo4j connection configuration, schema constraints and temporal indexes.
- Transactional, idempotent graph persistence with provenance checks and
  batch rollback on conflicts.
- Bounded read-only temporal retrieval with application-owned parameterized
  Cypher, UTC filters, entity/source filters and a 500-result maximum.
- Bounded multi-hop investigation path service with a five-hop hard ceiling,
  cycle protection, chronological validation, stable path deduplication and
  a 100-path cap. Every edge must resolve to its source record and retain its
  evidence quote, source URI and verification status.

- Deterministic Day 13 query routing selects lexical evidence search, temporal
  retrieval or multi-hop investigation paths using fixed route identifiers.
- Evidence answer contracts require every claim to reference known evidence
  IDs with source-record provenance, exact quotes, source URIs and verification
  status; coverage gaps are represented separately.
- Unified FastAPI investigation endpoint routes requests to lexical evidence,
  bounded temporal retrieval or bounded multi-hop paths. It validates request
  bounds and returns structured source-linked evidence without generating
  unsupported narrative claims.
- Human-reviewed entity alias proposal model with kind-scoped normalization,
  pending/approved/rejected decisions and conflict-safe approved resolution.
  Review decisions now have a file-backed SQLite persistence layer and an append-only decision event written atomically with the state change. Reviewer identities are still caller-supplied strings, not authenticated principals.

## Partially verified / work in progress

- Live Slack, GitHub and Jira access: clients exist, but live credentials,
  source permissions and real workspace collection have not been verified.
- LLM extraction: validation boundaries exist, but precision/recall and
  semantic correctness have not been evaluated against labelled data.
- Neo4j runtime: connection, schema, persistence, temporal retrieval and
  multi-hop path code have automated test coverage. A reproducible full live
  end-to-end run is still required before calling the graph pipeline
  operational.
- Integration quality: CI definitions and tests exist; the full release
  workflow and production operations still require verification.
- The investigation endpoint is implemented, but a reproducible live Neo4j
  end-to-end run is still required. The frontend does not yet consume this API
  for graph/timeline exploration.

## Not implemented yet

- Natural-language answer synthesis over graph results, constrained by the
  evidence contract.
- Authenticated reviewer authorization, tenant isolation, a shared multi-instance
  database, API/UI integration and safe graph identity promotion.
- Interactive graph canvas and timeline UI.
- Tenant-aware authorization, original-source permission enforcement,
  production authentication and deployment monitoring.
- A labelled evaluation suite with measured extraction accuracy, retrieval
  quality and citation validity.

## Progress calculation

- 16 of 22 planned development days have elapsed: **about 73% schedule
  completion**.
- This is not a feature-completion percentage. Feature completion is not
  represented as a single percentage because the repository has no agreed
  weighted scope or acceptance criteria for every product capability.
- Dashboard statuses describe code present in the current branch with
  corresponding tests/docs where applicable; they do not imply production
  readiness or successful live external operation.

## Existing UI evidence

The current frontend has a product evidence-explorer route and a review
dashboard. The evidence explorer supports lexical search, source filtering,
example query shortcuts, chronological result rendering and loading/error
states. There is no graph canvas, timeline visualization or conversational
answer page in the current product UI.

## Remaining roadmap

| Days | Milestone | Acceptance focus |
| --- | --- | --- |
| 15 | Entity alias review foundation | Kind-scoped aliases, explicit reviewer decisions and conflict rejection |
| 16 | Persistent trust workflow | Durable SQLite queue and atomic audit history implemented; authentication and graph promotion remain pending |
| 17–18 | Frontend investigation workspace | Real API-backed graph and timeline views; no mock claims |
| 19–20 | Evaluation and hardening | Synthetic golden set, citation checks, failure tests, resource limits |
| 21–22 | Release readiness | Reproducible setup, end-to-end demo, security review and documentation |

## Important caveats

Sample records in the repository are synthetic, not actual enterprise history.
The review dashboard is a project-review artifact; it does not itself add live
data access, semantic verification or production security capabilities.
