"""SQLite-backed persistence for human-reviewed entity alias proposals.

The store is intentionally independent of FastAPI and Neo4j. It persists review
decisions and an append-only audit event in one SQLite transaction; it does not
merge graph nodes or provide reviewer authentication.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .entity_resolution import AliasProposal, ReviewStatus, decide_alias


class ConcurrentReviewError(RuntimeError):
    """Raised when another reviewer has already changed a pending proposal."""


class SQLiteAliasStore:
    """Small durable review store suitable for local development and tests."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("SQLiteAliasStore requires a file-backed database for durability")
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._session() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS alias_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    alias TEXT NOT NULL,
                    canonical_name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    source_record_ids_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
                    reviewer TEXT,
                    review_note TEXT,
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT,
                    CHECK (
                        (status = 'pending' AND reviewer IS NULL AND reviewed_at IS NULL)
                        OR
                        (status IN ('approved', 'rejected') AND reviewer IS NOT NULL
                         AND reviewed_at IS NOT NULL)
                    )
                );
                CREATE INDEX IF NOT EXISTS idx_alias_proposals_status_created
                    ON alias_proposals(status, created_at);
                CREATE TABLE IF NOT EXISTS alias_review_events (
                    event_id TEXT PRIMARY KEY,
                    proposal_id TEXT NOT NULL REFERENCES alias_proposals(proposal_id),
                    previous_status TEXT NOT NULL,
                    new_status TEXT NOT NULL,
                    reviewer TEXT NOT NULL,
                    review_note TEXT,
                    occurred_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_alias_review_events_proposal
                    ON alias_review_events(proposal_id, occurred_at);
                """
            )

    @staticmethod
    def _to_model(row: sqlite3.Row) -> AliasProposal:
        return AliasProposal(
            alias=row["alias"],
            canonical_name=row["canonical_name"],
            kind=row["kind"],
            source_record_ids=tuple(json.loads(row["source_record_ids_json"])),
            status=row["status"],
            reviewer=row["reviewer"],
            review_note=row["review_note"],
        )

    def create(self, proposal: AliasProposal) -> str:
        """Persist a new pending proposal and return its opaque identifier."""
        if proposal.status != ReviewStatus.PENDING:
            raise ValueError("only pending proposals can be stored")
        proposal_id = uuid.uuid4().hex
        created_at = datetime.now(timezone.utc).isoformat()
        with self._session() as connection:
            connection.execute(
                """
                INSERT INTO alias_proposals (
                    proposal_id, alias, canonical_name, kind, source_record_ids_json,
                    status, reviewer, review_note, created_at, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?, NULL)
                """,
                (
                    proposal_id,
                    proposal.alias,
                    proposal.canonical_name,
                    proposal.kind,
                    json.dumps(proposal.source_record_ids),
                    ReviewStatus.PENDING.value,
                    created_at,
                ),
            )
        return proposal_id

    def get(self, proposal_id: str) -> AliasProposal | None:
        with self._session() as connection:
            row = connection.execute(
                "SELECT * FROM alias_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        return self._to_model(row) if row else None

    def list(self, status: ReviewStatus | None = None) -> list[AliasProposal]:
        with self._session() as connection:
            if status is None:
                rows = connection.execute(
                    "SELECT * FROM alias_proposals ORDER BY created_at, proposal_id"
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM alias_proposals WHERE status = ? "
                    "ORDER BY created_at, proposal_id",
                    (status.value,),
                ).fetchall()
        return [self._to_model(row) for row in rows]

    def decide(
        self,
        proposal_id: str,
        status: ReviewStatus,
        reviewer: str,
        note: str | None = None,
    ) -> AliasProposal:
        """Atomically persist one decision and its audit event.

        A conditional update ensures two concurrent reviewers cannot both decide
        the same pending proposal. The audit event is committed with the decision.
        """
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM alias_proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"unknown alias proposal: {proposal_id}")
            pending = self._to_model(row)
            reviewed = decide_alias(pending, status, reviewer, note)
            reviewed_at = datetime.now(timezone.utc).isoformat()
            result = connection.execute(
                """
                UPDATE alias_proposals
                SET status = ?, reviewer = ?, review_note = ?, reviewed_at = ?
                WHERE proposal_id = ? AND status = ?
                """,
                (
                    reviewed.status.value,
                    reviewed.reviewer,
                    reviewed.review_note,
                    reviewed_at,
                    proposal_id,
                    ReviewStatus.PENDING.value,
                ),
            )
            if result.rowcount != 1:
                raise ConcurrentReviewError(
                    "proposal was already reviewed by another operation"
                )
            connection.execute(
                """
                INSERT INTO alias_review_events (
                    event_id, proposal_id, previous_status, new_status,
                    reviewer, review_note, occurred_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid.uuid4().hex,
                    proposal_id,
                    ReviewStatus.PENDING.value,
                    reviewed.status.value,
                    reviewed.reviewer,
                    reviewed.review_note,
                    reviewed_at,
                ),
            )
        return reviewed

    def audit_events(self, proposal_id: str) -> list[dict[str, Any]]:
        """Return ordered audit events; callers cannot mutate stored history."""
        with self._session() as connection:
            rows = connection.execute(
                """
                SELECT previous_status, new_status, reviewer, review_note, occurred_at
                FROM alias_review_events
                WHERE proposal_id = ?
                ORDER BY occurred_at, event_id
                """,
                (proposal_id,),
            ).fetchall()
        return [dict(row) for row in rows]
