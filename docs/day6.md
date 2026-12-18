# Day 6 — Local knowledge extraction

The extraction CLI consumes the Day 5 snapshot and uses LlamaIndex's Ollama integration to propose typed relationship triples. Each candidate includes an exact supporting quote, source ID, URI, event time and model name. The model cannot supply provenance fields. Invalid JSON, unknown predicates, missing entities and fabricated quotes fail closed. Duplicate candidates are removed within each record. Output is published atomically only after all records succeed.

## Windows setup

Install Ollama from https://ollama.com/download and start it locally. From backend, in the existing virtual environment:

    python -m pip install -r requirements-extraction.txt
    ollama pull llama3.2:3b
    python -m app.pipeline
    python -m app.extract_cli
    python -m pytest -q

Output: artifacts/extraction/candidates.json (repository root). The 3B model is a resource-conscious default; --model overrides it. Run heavy services separately on 8 GB RAM. No paid API required. Only synthetic records should be used until source access controls are implemented.

## Limitations

Exact quote and entity checks are lexical, not semantic entailment; a model may still propose a wrong relation. All results are explicitly marked candidates requiring review. The tests use injected fake model responses, not live LLM inference. The real Ollama integration and extraction quality require local verification. No confidence score is fabricated. Entity resolution, full ontology coverage, graph persistence, and the UI are future milestones. The CLI fails rather than silently dropping a malformed record. The Airflow DAG and existing API are unchanged.
