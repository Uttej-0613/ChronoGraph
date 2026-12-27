# Day 13 — Query routing and grounded answer contracts

Day 13 adds a deterministic routing boundary above the Day 11 temporal query
service, Day 12 investigation path service, and existing lexical evidence
search.

## Supported routes

| Question shape | Route | Current requirement |
| --- | --- | --- |
| Relationship chain / how connected | `investigation_paths` | Stable `entity:<64 lowercase hex>` ID required |
| Timeline / before / after / during / sequence | `temporal_events` | Time bounds are supplied by a later API layer |
| Other evidence lookup | `evidence_search` | Bounded lexical query |

The router is intentionally deterministic and conservative. It selects only
one of three fixed route identifiers; it does not create Cypher, interpolate
query text into database statements, infer dates, or invoke an LLM. Unknown
question shapes fall back to lexical evidence search. The router's keyword
rules are a first routing baseline, not a semantic classifier.

## Answer contract

`EvidenceReference` retains a stable evidence ID, source-record ID, original
source URI, exact quote and verification status. `AnswerClaim` must cite one
or more known evidence IDs. Validation rejects uncited claims, unknown or
duplicate evidence references, missing quotes, and missing source provenance.
Coverage gaps are represented separately so absence of evidence is not
rewritten as a positive assertion.

A candidate relationship remains a candidate. A citation proves where the
claim came from, not that the underlying claim is semantically true.

## Tests

From the backend directory:

```powershell
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -p test_query_router.py -v
.\\.venv\\Scripts\\python.exe -m pytest -q
```

The tests are deterministic and do not require Neo4j, external APIs, or an LLM.

## Not included

This is a routing and validation foundation. It does not yet expose a public
investigation endpoint, synthesize natural-language answers, parse natural
language date ranges, perform alias resolution, or render graph/timeline UI.
Those require explicit integration and evaluation in subsequent milestones.
