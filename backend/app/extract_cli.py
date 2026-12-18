"""Extract candidate triples from a Day 5 snapshot using local Ollama."""
import argparse
import json
from pathlib import Path
from .extraction import extract, local_completer
from .pipeline import ROOT, atomic_json
from .schemas import SourceRecord

def run(snapshot: Path, output: Path, complete, model: str):
    if snapshot.resolve() == output.resolve():
        raise ValueError("input and output must differ")
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    records = [SourceRecord.model_validate(row) for row in payload["records"]]
    if len({r.id for r in records}) != len(records):
        raise ValueError("duplicate input IDs")
    triples = []
    for record in sorted(records, key=lambda r: (r.occurred_at, r.id)):
        triples.extend(extract(record, complete, model))
    atomic_json(output, {"model": model, "records_processed": len(records),
                         "triples": triples})
    return len(triples)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "artifacts/offline/snapshot.json")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/extraction/candidates.json")
    parser.add_argument("--model", default="llama3.2:3b")
    args = parser.parse_args()
    try:
        count = run(args.input, args.output, local_completer(args.model), args.model)
    except Exception as exc:
        parser.exit(1, f"Extraction failed: {type(exc).__name__}; no new output published\n")
    print(f"Published {count} candidate triples to {args.output}")

if __name__ == "__main__":
    main()
