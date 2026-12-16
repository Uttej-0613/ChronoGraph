"""Collect authorized GitHub PRs or Jira issues into normalized JSON."""
import argparse
import os
from pathlib import Path

from .enterprise_connectors import ConnectorError, collect_github, collect_jira, github_client, jira_client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="source", required=True)
    gh = sub.add_parser("github")
    gh.add_argument("owner")
    gh.add_argument("repo")
    jira = sub.add_parser("jira")
    jira.add_argument("jql")
    for command in (gh, jira):
        command.add_argument("output", type=Path)
        command.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.source == "github":
            result = collect_github(github_client(os.getenv("GITHUB_TOKEN", "")), args.owner, args.repo, args.max_pages)
        else:
            client = jira_client(os.getenv("JIRA_ORIGIN", ""), os.getenv("JIRA_EMAIL", ""), os.getenv("JIRA_API_TOKEN", ""))
            result = collect_jira(client, args.jql, args.max_pages)
        args.output.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except (ConnectorError, ValueError, OSError) as exc:
        parser.exit(2, f"Collection failed: {type(exc).__name__}\n")
    print(f"Accepted: {len(result.records)}; rejected: {len(result.rejected)}; duplicates: {result.duplicates}")
    return 1 if result.rejected else 0


if __name__ == "__main__":
    raise SystemExit(main())
