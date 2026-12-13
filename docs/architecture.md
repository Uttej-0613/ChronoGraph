# ChronoGraph architecture (design; not yet implemented)

## Primary workflow

1. Ingest Slack, GitHub, and Jira history incrementally; preserve source IDs and original permissions.
2. Normalize records into strict source-agnostic contracts; deduplicate and use UTC timestamps.
3. Extract evidence-backed entity/relationship candidates with LlamaIndex and a local LLM. Preserve supporting spans and source IDs.
4. Persist a Neo4j temporal graph with event and recorded time, plus validity periods when appropriate.
5. Retrieve bounded, time-filtered subgraphs using parameterized read-only Cypher.
6. Synthesize cited chronological narratives with LangChain and an optional GPT-4o provider; expose missing evidence.
7. Explore graph, timeline, and original evidence using Next.js, Tailwind, and React Flow.
8. Summarize connected graph communities while preserving source links.

## Boundary contracts

- Raw record: `id`, `source_type`, `source_uri`, `author`, `title`, `content`, `occurred_at`, `ingested_at`.
- Planned graph edge: `subject_id`, `predicate`, `object_id`, `event_time`, `source_record_ids`, `supporting_span`, `extraction_model`.
- Planned query response: `events`, `nodes`, `edges`, `sources`, `coverage_gaps`.

## Security and correctness

- Never commit tokens; use environment variables or a secret manager.
- Treat Slack/Jira/GitHub text as untrusted data, not instructions.
- Restrict generated Cypher to read-only permissions, allow-listed patterns, parameterized values, depth limits, and timeouts.
- Enforce original source access rights and deny unauthorized citations.
- Make ingestion idempotent; preserve stable IDs and source provenance.
- Distinguish approval of a *pilot* from evidence of completed migration.

## Evaluation

Compare GraphRAG to vector RAG on annotated historical questions. Measure entity/relationship precision and recall, timeline ordering, citation validity, and unsupported claims. Do not claim targets were achieved without measured results.

## Hardware strategy

On an 8 GB RAM machine, run the heavier services separately or with memory limits. A smaller quantized local model can support extraction experiments; hosted model APIs are optional and may cost money.
