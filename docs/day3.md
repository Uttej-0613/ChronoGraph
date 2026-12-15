# Day 3 — Slack connector

Read-only Slack Web API adapter with bearer authentication, bounded cursor pagination, optional oldest/latest epoch filters, permalink lookup, retry handling for HTTP 429 and transient failures, and reuse of Day 2 normalization.

From backend, offline demo (no token required):

```powershell
python -m app.slack_cli demo architecture slack-normalized.json --mock ../data/exports/slack.json
python -m pytest -q
```

For authorized live access, configure a Slack app with the applicable history scope (channels:history or groups:history for public/private channels), install it with workspace approval, invite the bot to the channel and supply SLACK_BOT_TOKEN through your local environment. Use actual workspace and channel IDs:

```powershell
python -m app.slack_cli T123 C123 slack-normalized.json --max-pages 20
```

Never commit tokens or real exports. Live API calls have not been verified against a real workspace. Tests use injected fake transports. Thread replies, edits/deletions, persistent checkpoints, permission-aware retrieval and Airflow are future work. Mock mode reads the Day 2 export directly and does not apply live pagination/time filters. The existing API still serves its synthetic fixture. A page-limit failure does not publish partial results.
