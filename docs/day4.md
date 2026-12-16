# Day 4 — GitHub and Jira connectors

Read-only authenticated GitHub pull request and Jira Cloud issue collection, bounded pagination, retry handling, source references and Jira ADF text extraction. Existing Day 2 normalization is reused.

From backend, with authorized credentials set in the environment:

```powershell
python -m app.enterprise_cli github OWNER REPO github-normalized.json
python -m app.enterprise_cli jira "project = PLAT ORDER BY created ASC" jira-normalized.json
python -m pytest -q
```

GitHub requires GITHUB_TOKEN with repository read access. Jira requires JIRA_ORIGIN (HTTPS site origin), JIRA_EMAIL and JIRA_API_TOKEN. Only use approved sites and credentials. Never commit real exports or secrets. Offline testing uses injected transports and the existing Day 2 mock export CLI.

Limitations: live API access has not been tested; GitHub PR comments, commits, Jira changelogs and cross-run persistence are not yet collected. Jira ADF conversion is basic text extraction. Empty descriptions are rejected by the existing strict schema. GitHub primary rate-limit 403 responses fail rather than retry. The API still serves the original fixture; Airflow integration is next.
