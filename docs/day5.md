# Day 5 — Airflow orchestration

The daily `chronograph_mock_ingestion` DAG runs three independent ingestion tasks, then publishes a single chronological snapshot after all succeed. It uses the existing mock exports and Day 2 normalization code. The live connectors from Days 3–4 remain separate; no workspace credentials are necessary.

## Offline run (Windows or Linux)

From the backend directory, using the existing Python environment:

    python -m app.pipeline
    python -m pytest -q

The resulting `artifacts/offline/snapshot.json` contains per-source counts, duplicate count, and normalized evidence records (4 records in the supplied mock exports). This path is within the repository root; generated artifacts are gitignored. A failed stage never replaces the final snapshot.

## Actual Airflow run (Linux / WSL2, Python 3.12)

Use a separate virtual environment from the backend server. From the repository root:

    python3.12 -m venv .venv-airflow
    source .venv-airflow/bin/activate
    pip install "apache-airflow==2.11.0" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.11.0/constraints-3.12.txt"
    pip install "apache-airflow==2.11.0" "pydantic>=2.8,<3"
    export AIRFLOW_HOME="$PWD/artifacts/airflow-home"
    export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
    export AIRFLOW__CORE__LOAD_EXAMPLES=False
    airflow db migrate
    airflow dags test chronograph_mock_ingestion 2026-12-17

Run `airflow standalone` for a local scheduler and UI if desired. SQLite is for development only. See the [Airflow 2.11 documentation](https://airflow.apache.org/docs/apache-airflow/2.11.0/installation/index.html).

## Reliability boundaries

- Daily UTC schedule; no historical catchup; at most one active DAG run; one retry per task.
- Run-specific artifact directories isolate separate DAG runs; the filesystem must be shared across tasks. XComs contain paths, not source text.
- Each source stage and the final snapshot are written atomically. An invalid row causes the task to fail instead of silently publishing incomplete data.
- Duplicate counting is intra-batch; cross-run synchronization and persistent database upserts are deferred.
- This DAG is intentionally mock-only, not a production deployment. Actual execution requires Airflow installed in WSL2/Linux. The API continues to serve its original Day 1 fixture.
