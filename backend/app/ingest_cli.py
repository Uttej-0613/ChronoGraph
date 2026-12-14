"""Run offline ingestion: python -m app.ingest_cli slack workspace/channel input.json output.json."""
import argparse
import json
from pathlib import Path

from .ingestion import ingest
from .schemas import SourceType


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=[s.value for s in SourceType])
    parser.add_argument("namespace")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        rows = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("input must be a JSON array")
        if args.input.resolve() == args.output.resolve():
            raise ValueError("input and output must differ")
        result = ingest(SourceType(args.source), args.namespace, rows)
        args.output.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Ingestion failed: {type(exc).__name__}\n")
    print(f"Accepted: {len(result.records)}; duplicates: {result.duplicates}; rejected: {len(result.rejected)}")
    return 1 if result.rejected else 0


if __name__ == "__main__":
    raise SystemExit(main())
