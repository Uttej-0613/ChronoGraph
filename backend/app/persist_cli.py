"""Load a Day 5 snapshot and matching Day 6 extraction into Neo4j."""
import argparse
import json
from pathlib import Path

from .graph_connection import GraphConfigurationError, GraphSettings
from .graph_store import persist_batch
from .pipeline import ROOT

MAX_INPUT_BYTES = 128 * 1024 * 1024


def read_payload(path: Path) -> dict:
    with path.open("rb") as file:
        raw = file.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("input exceeds size limit")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("expected JSON object")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "artifacts/offline/snapshot.json")
    parser.add_argument("--candidates", type=Path, default=ROOT / "artifacts/extraction/candidates.json")
    args = parser.parse_args()
    try:
        summary = persist_batch(GraphSettings.from_env(), read_payload(args.snapshot), read_payload(args.candidates))
    except GraphConfigurationError as exc:
        parser.exit(2, f"Neo4j configuration error: {exc}\n")
    except Exception as exc:
        parser.exit(1, f"Graph import failed ({type(exc).__name__}); verify inputs and schema.\n")
    print(f"Graph import committed: {summary.records} sources, "
          f"{summary.entities} entities, {summary.relationships} relationships processed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
