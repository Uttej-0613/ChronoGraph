"""Idempotent Neo4j Community-compatible graph schema initialization."""

from typing import get_args

from .extraction import Predicate
from .graph_connection import GraphSettings, open_driver

# All identifiers come from the fixed extraction schema, never user/LLM input.
CONSTRAINTS = {
    "cg_entity_id": "FOR (n:Entity) REQUIRE n.id IS UNIQUE",
    "cg_source_id": "FOR (n:SourceRecord) REQUIRE n.id IS UNIQUE",
}
INDEXES = {
    "cg_entity_name": "FOR (n:Entity) ON (n.kind, n.name)",
    "cg_source_time": "FOR (n:SourceRecord) ON (n.occurred_at)",
}
for predicate in get_args(Predicate):
    key = predicate.lower()
    CONSTRAINTS[f"cg_{key}_id"] = f"FOR ()-[r:{predicate}]-() REQUIRE r.id IS UNIQUE"
    INDEXES[f"cg_{key}_time"] = f"FOR ()-[r:{predicate}]-() ON (r.timestamp)"


def schema_statements() -> tuple[str, ...]:
    return (
        *(f"CREATE CONSTRAINT {name} IF NOT EXISTS {pattern}"
          for name, pattern in CONSTRAINTS.items()),
        *(f"CREATE RANGE INDEX {name} IF NOT EXISTS {pattern}"
          for name, pattern in INDEXES.items()),
    )


def initialize_schema(settings: GraphSettings, *, driver_factory=open_driver) -> int:
    """Execute DDL explicitly, await indexes and check expected schema names.

    Each DDL statement commits independently; a failed run can safely be retried.
    No graph nodes or relationships are inserted.
    """
    statements = schema_statements()
    with driver_factory(settings) as driver:
        driver.verify_connectivity()
        with driver.session(database=settings.database, default_access_mode="WRITE") as session:
            for statement in statements:
                session.run(statement).consume()
            session.run("CALL db.awaitIndexes(60)").consume()
            constraints = {row["name"] for row in session.run("SHOW CONSTRAINTS YIELD name")}
            indexes = {row["name"] for row in session.run("SHOW INDEXES YIELD name")}
            if not CONSTRAINTS.keys() <= constraints or not INDEXES.keys() <= indexes:
                raise RuntimeError("Expected graph schema objects are missing.")
    return len(statements)
