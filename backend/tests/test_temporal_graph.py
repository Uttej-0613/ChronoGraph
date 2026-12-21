import unittest
from datetime import datetime, timezone
from typing import get_args
from unittest.mock import MagicMock

from pydantic import ValidationError

from app.extraction import Predicate
from app.graph_connection import GraphSettings
from app.graph_schema import CONSTRAINTS, INDEXES, initialize_schema, schema_statements
from app.schemas import SourceRecord
from app.temporal_graph import CandidateTriple, prepare_observation


class TemporalGraphTests(unittest.TestCase):
    def setUp(self):
        self.source = SourceRecord(
            id="slack:1", source_type="slack", source_uri="https://example.org/slack/1",
            author="Engineer A", title="Migration discussion",
            content="Engineer A supports GCP. Engineer A still supports GCP.",
            occurred_at="2023-04-12T10:00:00+05:30",
            ingested_at="2026-12-21T00:00:00Z",
        )
        self.candidate = {
            "subject": {"kind": "Person", "name": "Engineer A"},
            "object": {"kind": "Technology", "name": "GCP"},
            "predicate": "ADVOCATED_FOR",
            "evidence": "Engineer A supports GCP.",
            "source_record_id": self.source.id, "source_uri": self.source.source_uri,
            "event_time": "2023-04-12T10:00:00+05:30", "extraction_model": "mock",
            "verification": "candidate_requires_semantic_review",
        }

    def observation(self, source=None, **changes):
        return prepare_observation(
            CandidateTriple.model_validate({**self.candidate, **changes}),
            source if source is not None else self.source,
        )

    def test_source_backed_observation(self):
        obs = self.observation()
        rel = obs.relationship
        self.assertEqual(rel.source_record_id, obs.source.id)
        self.assertEqual(rel.source_uri, obs.source.source_uri)
        self.assertEqual(rel.timestamp, datetime(2023, 4, 12, 4, 30, tzinfo=timezone.utc))
        self.assertEqual(obs.subject.observed_at, rel.timestamp)
        self.assertEqual(obs.object.observed_at, rel.timestamp)
        self.assertEqual(rel.subject_id, obs.subject.id)
        self.assertEqual(rel.object_id, obs.object.id)
        self.assertEqual(rel.verification, "candidate_requires_semantic_review")

    def test_stable_ids_ignore_extraction_model_and_equivalent_timestamp(self):
        first = self.observation()
        second = self.observation(extraction_model="another", event_time="2023-04-12T04:30:00Z")
        self.assertEqual(first.relationship.id, second.relationship.id)

    def test_entity_identity_casefolded_but_kind_sensitive(self):
        first = self.observation()
        case = self.observation(object={"name": "gcp", "kind": "Technology"})
        other_kind = self.observation(object={"name": "GCP", "kind": "ArchitecturePattern"})
        self.assertEqual(first.object.id, case.object.id)
        self.assertNotEqual(first.object.id, other_kind.object.id)

    def test_preserve_distinct_evidence_and_sources(self):
        first = self.observation()
        second = self.observation(evidence="Engineer A still supports GCP.")
        another = self.source.model_copy(update={"id": "slack:2"})
        third = self.observation(source=another, source_record_id=another.id)
        self.assertEqual(len({x.relationship.id for x in (first, second, third)}), 3)
        self.assertEqual(first.subject.id, third.subject.id)

    def test_reject_altered_provenance(self):
        for changes in ({"source_record_id": "slack:fake"},
                        {"source_uri": "https://example.org/fake"},
                        {"event_time": "2023-04-13T04:30:00Z"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.observation(**changes)

    def test_reject_invented_quote_and_entity(self):
        with self.assertRaises(ValueError):
            self.observation(evidence="GCP migration was completed.")
        with self.assertRaises(ValueError):
            self.observation(object={"kind": "Technology", "name": "Azure"})

    def test_reject_naive_time_unknown_predicate_and_verified_claim(self):
        for changes in ({"event_time": "2023-04-12T10:00:00"},
                        {"predicate": "MADE_UP"},
                        {"verification": "verified"}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.observation(**changes)


class GraphSchemaTests(unittest.TestCase):
    def test_schema_covers_every_predicate_and_uses_idempotent_ddl(self):
        statements = schema_statements()
        self.assertEqual(len(statements), 20)
        self.assertEqual(len(set(statements)), 20)
        self.assertTrue(all("IF NOT EXISTS" in s for s in statements))
        for predicate in get_args(Predicate):
            self.assertTrue(any(f"[r:{predicate}]" in s and "r.id IS UNIQUE" in s for s in statements))
            self.assertTrue(any(f"[r:{predicate}]" in s and "r.timestamp" in s for s in statements))

    def setUp(self):
        self.factory = MagicMock()
        self.driver = self.factory.return_value.__enter__.return_value
        self.session = self.driver.session.return_value.__enter__.return_value
        self.settings = GraphSettings.from_env({"NEO4J_PASSWORD": "private"})

    def test_initialization_explicit_write_and_idempotent(self):
        ddl = MagicMock()
        def run(statement):
            if statement.startswith("SHOW CONSTRAINTS"):
                return [{"name": name} for name in CONSTRAINTS]
            if statement.startswith("SHOW INDEXES"):
                return [{"name": name} for name in INDEXES]
            return ddl
        self.session.run.side_effect = run
        for _ in range(2):
            self.assertEqual(initialize_schema(self.settings, driver_factory=self.factory), 20)
        self.assertEqual(ddl.consume.call_count, 42)
        self.driver.session.assert_called_with(database="neo4j", default_access_mode="WRITE")

    def test_missing_schema_fails_and_closes_driver(self):
        with self.assertRaises(RuntimeError):
            initialize_schema(self.settings, driver_factory=self.factory)
        self.factory.return_value.__exit__.assert_called_once()
        self.driver.session.return_value.__exit__.assert_called_once()
