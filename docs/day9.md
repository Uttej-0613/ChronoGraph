# Temporal evidence milestone (Day 9)
The new /api/v1/timeline endpoint returns bounded chronological source records and an evidence graph. Start the API per README and request:
```
GET /api/v1/timeline?q=GCP&end=2023-03-31T23%3A59%3A59Z&expand_authors=true
```
Time bounds are inclusive and must include a timezone. Author and source filters apply to both direct and expanded evidence. Expansion is opt-in, limited to records sharing a recorded author label, and never equates labels with unique people. Citation source URIs and event IDs remain attached. The endpoint is deterministic and operates on the existing sample fixture, not a live Neo4j database; no LLM or API key is required. It does not assert a migration happened or infer motives.

Next milestone: wire an explicitly configured validated ingestion snapshot into the API, persist provenance-bearing candidate edges in Neo4j, require semantic review, and benchmark temporal retrieval versus the lexical baseline. Do not expose generated Cypher directly.
