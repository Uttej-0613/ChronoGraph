"""Opt-in connection to Neo4j; never required for the evidence API."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit


class GraphConfigurationError(ValueError):
    """Missing or invalid graph settings (messages must not contain secrets)."""


@dataclass(frozen=True)
class GraphSettings:
    uri: str
    user: str
    password: str = field(repr=False)
    database: str = "neo4j"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "GraphSettings":
        env = os.environ if env is None else env
        uri = env.get("NEO4J_URI", "bolt://127.0.0.1:7687")
        try:
            parsed = urlsplit(uri)
            valid = (
                parsed.scheme in {"bolt", "bolt+s", "bolt+ssc", "neo4j", "neo4j+s", "neo4j+ssc"}
                and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and parsed.path in {"", "/"} and not parsed.query and not parsed.fragment
                and not any(c.isspace() for c in uri)
            )
            port = parsed.port
            valid = valid and (port is None or 1 <= port <= 65535)
        except ValueError:
            valid = False
        if not valid:
            raise GraphConfigurationError("NEO4J_URI must be a valid Bolt/Neo4j URI without credentials.")
        user = env.get("NEO4J_USER", "neo4j")
        password = env.get("NEO4J_PASSWORD", "")
        database = env.get("NEO4J_DATABASE", "neo4j")
        if not user.strip() or not password.strip() or not database.strip():
            raise GraphConfigurationError("NEO4J_USER, NEO4J_PASSWORD and NEO4J_DATABASE must be nonempty.")
        return cls(uri, user, password, database)


def open_driver(settings: GraphSettings):
    """Create a driver; caller owns its lifetime."""
    from neo4j import GraphDatabase

    return GraphDatabase.driver(
        settings.uri,
        auth=(settings.user, settings.password),
        connection_timeout=5.0,
        connection_acquisition_timeout=10.0,
        max_transaction_retry_time=0.0,
        max_connection_pool_size=5,
    )


def check_connection(settings: GraphSettings, *, driver_factory=open_driver) -> None:
    """Authenticate and execute a harmless query against the selected database."""
    with driver_factory(settings) as driver:
        driver.verify_connectivity()
        with driver.session(database=settings.database, default_access_mode="READ") as session:
            result = session.run("RETURN 1 AS ready")
            record = result.single(strict=True)
            if record["ready"] != 1:
                raise RuntimeError("Unexpected Neo4j probe response.")
            result.consume()
