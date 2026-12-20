# Free-tier research demo

This branch wraps the existing Day 8 evidence-search API and Next.js UI in a single Docker web service. Only the fictional sample records are copied into the container; live Slack/GitHub/Jira ingestion, Airflow, Neo4j, graph reasoning and LLM inference are excluded. No credentials or persistent volume are needed.

Local qualification (Docker required):

```sh
docker build -f Dockerfile.demo -t chronograph-demo .
docker run --rm -p 10000:10000 chronograph-demo
curl -fsS http://localhost:10000/api/health
curl -fsS 'http://localhost:10000/api/search?q=GCP'
```

Open http://localhost:10000 and test the example search and source filter. The Render Blueprint requests one **Free** instance with an end-to-end readiness check. Select the `deployment-demo` branch when connecting the Blueprint, confirm that the estimate is $0, and decline paid resources. Free instances may sleep or exhaust their quotas. The Docker build, actual free-tier memory usage and public URL must be verified after the first deployment. Do not expose actual enterprise records or connect live credentials to this demo.
