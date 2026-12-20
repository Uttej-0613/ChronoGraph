# Day 8 — Neo4j infrastructure

The evidence API and frontend still run without Neo4j. The database is opt-in
until the temporal schema and persistence layer are implemented.

## Windows local setup

Install Docker Desktop with the WSL2 backend if not already available. From
the repository root in PowerShell, with Docker running:

```powershell
$secret = Read-Host "Neo4j password (at least 8 characters)" -AsSecureString
$env:NEO4J_PASSWORD = [System.Net.NetworkCredential]::new("", $secret).Password
docker compose up -d
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.graph_cli
```

If the service is still starting, wait and rerun the last command. Expected
success: `Neo4j connection OK; read-only query succeeded.` Open
http://127.0.0.1:7474 and use Bolt at `bolt://127.0.0.1:7687`, user `neo4j`.
The password is the one you entered. Do not commit credentials. In a new
terminal, set the password again before invoking the diagnostic.

| Setting | Default |
| --- | --- |
| NEO4J_URI | bolt://127.0.0.1:7687 |
| NEO4J_USER | neo4j |
| NEO4J_PASSWORD | Required, no default |
| NEO4J_DATABASE | neo4j |

The Python process reads its environment, not .env files automatically.
The Compose deployment uses the built-in neo4j user. For alternative
deployments set the user/database/URI in the Python process environment.
Use a certificate-verified URI (bolt+s or neo4j+s) for a remote deployment.

The probe verifies authentication and proves a query can execute in the
selected database. It cannot prove graph data exists or enforce database-wide
read-only permissions; its fixed query does not write anything.

## Stop / restart

From the repository root, with the password still configured:

```powershell
docker compose stop
# Later:
docker compose up -d
```

The named volume persists between restarts. The initial password applies
only on first initialization; changing the environment does not reset
the existing database password. Do not remove the volume to troubleshoot
unless you intend to delete its contents.

The local memory allocation (256 MiB initial heap, 512 MiB maximum heap,
256 MiB page cache) is intended for small development graphs on an 8 GB
laptop; actual Docker/Neo4j memory usage will be higher. These are not
production sizing recommendations.

## Validation

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Mocked unit tests validate configuration, query, cleanup and CLI errors.
The backend CI smoke job starts a disposable actual Neo4j container and
runs the same CLI. No enterprise data or LLM credentials are needed.

Next: define timestamped graph entities, evidence provenance and constraints.

References: [Neo4j Python driver connection manual](https://neo4j.com/docs/python-manual/current/connect/),
[Neo4j Docker configuration](https://neo4j.com/docs/operations-manual/current/docker/configuration/).
