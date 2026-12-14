# Day 2 — Offline ingestion foundation

Implemented source-specific normalization for Slack messages, GitHub PRs and Jira issues; stable namespace-aware IDs; UTC timestamps; chronological ordering; batch deduplication and rejection reporting. All examples are fictional.

From the backend directory:

```powershell
python -m app.ingest_cli slack demo/architecture ../data/exports/slack.json slack-normalized.json
python -m app.ingest_cli github demo/platform ../data/exports/github.json github-normalized.json
python -m app.ingest_cli jira demo/platform ../data/exports/jira.json jira-normalized.json
python -m pytest -q
```

Outputs contain records, rejected row indexes and duplicate counts. Exit code 1 indicates rejected rows; 2 indicates invalid input or I/O failure.

Limitations: adapters accept simplified JSON exports, not all provider payload variants (Jira rich-text descriptions and Slack permalink resolution are future work). Deduplication is within a batch; persistent cross-run upserts, live API authentication, Airflow, and graph extraction are not yet implemented. The existing read-only API still serves its Day 1 fixture. Do not commit real enterprise exports or normalized outputs.
