"""Fetch authorized channel history or normalize a local mock export."""
import argparse
import json
from pathlib import Path

from .ingestion import ingest
from .schemas import SourceType
from .slack_connector import SlackError, client_from_env, collect_slack


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace")
    parser.add_argument("channel")
    parser.add_argument("output", type=Path)
    parser.add_argument("--mock", type=Path)
    parser.add_argument("--oldest")
    parser.add_argument("--latest")
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.mock:
            if args.mock.resolve() == args.output.resolve():
                raise ValueError("input and output must differ")
            rows = json.loads(args.mock.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                raise ValueError("expected JSON array")
            result = ingest(SourceType.SLACK, args.workspace + "/" + args.channel, rows)
        else:
            result = collect_slack(client_from_env(), args.workspace, args.channel,
                                   oldest=args.oldest, latest=args.latest,
                                   max_pages=args.max_pages)
        args.output.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except (SlackError, ValueError, OSError) as exc:
        parser.exit(2, f"Slack ingestion failed: {type(exc).__name__}\n")
    print(f"Accepted: {len(result.records)}; rejected: {len(result.rejected)}; duplicates: {result.duplicates}")
    return 1 if result.rejected else 0


if __name__ == "__main__":
    raise SystemExit(main())
