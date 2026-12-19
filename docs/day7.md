# Day 7 — Evidence explorer

Next.js App Router, TypeScript and Tailwind CSS provide a chat-style interface for the existing synthetic evidence API. The search endpoint performs token overlap retrieval, selects up to 20 matches and returns them in chronological order. No LLM-generated answers are claimed.

## Run locally (two PowerShell terminals, from repository root)

Terminal 1:

    cd backend
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

Terminal 2:

    cd frontend
    npm.cmd install
    npm.cmd run dev -- --hostname 127.0.0.1

Open http://localhost:3000. If the backend virtual environment does not exist, follow README setup first. Search AWS GCP, filter Slack, and inspect source references. Stop the backend to exercise the error state.

## Verification and limits

Backend regression tests cover search, chronological order, filtering, empty results and input limits. Frontend CI builds the TypeScript application; browser interaction and real LLM inference still require verification. Dependencies use compatible ranges and npm generates a lockfile on install; commit a reviewed lockfile before deployment. The proxy is intentionally fixed to loopback and supports only the synthetic fixture. No auth, graph query, conversation reasoning or live source access yet. Do not expose this development server publicly.

Week 1 implemented: API, mock normalization, source connectors, Airflow mock DAG, candidate extraction and evidence explorer. Live source and LLM validation remain open. Week 2 starts with Neo4j.
