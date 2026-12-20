"""Read-only Neo4j smoke check with secret-safe errors."""

import sys

from .graph_connection import GraphConfigurationError, GraphSettings, check_connection


def main() -> int:
    try:
        settings = GraphSettings.from_env()
        check_connection(settings)
    except GraphConfigurationError as exc:
        print(f"Neo4j configuration error: {exc}", file=sys.stderr)
        return 2
    except ImportError:
        print("Neo4j driver missing; install backend requirements.", file=sys.stderr)
        return 2
    except Exception:
        # Some driver errors include connection details. Do not echo them.
        print("Neo4j check failed. Verify service, credentials and database.", file=sys.stderr)
        return 1
    print("Neo4j connection OK; read-only query succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
