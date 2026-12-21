"""Explicitly initialize graph constraints and indexes in Neo4j."""

import sys

from .graph_connection import GraphConfigurationError, GraphSettings
from .graph_schema import initialize_schema


def main() -> int:
    try:
        count = initialize_schema(GraphSettings.from_env())
    except GraphConfigurationError as exc:
        print(f"Neo4j configuration error: {exc}", file=sys.stderr)
        return 2
    except ImportError:
        print("Neo4j driver missing; install backend requirements.", file=sys.stderr)
        return 2
    except Exception:
        print("Graph schema initialization failed; check database access and schema conflicts.",
              file=sys.stderr)
        return 1
    print(f"Graph schema ready: {count} constraints/indexes checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
