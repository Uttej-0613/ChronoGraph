"""Publish one explicit, validated snapshot; never called automatically by API."""
import argparse
import json
from pathlib import Path
from .graph_connection import GraphSettings
from .graph_snapshot import publish, snapshot_payload
from .storage import load_snapshot

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--write", action="store_true", help="Explicitly authorize publication to the configured database")
    args = parser.parse_args()
    try:
        records = load_snapshot(args.input)
        if not args.write:
            snapshot_id, payload = snapshot_payload(records)
            print(json.dumps({"mode": "preview_only", "snapshot_id": snapshot_id, "record_count": len(payload)}))
            return
        print(json.dumps(publish(GraphSettings.from_env(), records)))
    except Exception:
        parser.exit(1, "Publication failed. Check snapshot and graph settings; database details withheld.\n")
if __name__ == "__main__":
    main()
