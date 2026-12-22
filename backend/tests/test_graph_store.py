import copy
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.graph_connection import GraphSettings, open_driver
from app.graph_store import ImportSummary, prepare_batch, persist_batch
from app.graph_schema import initialize_schema


def fixture():
    """Two events, same endpoints; first timestamp is deliberately later."""
    records = []
    triples = []
    for key, timestamp in (("a", "2023-05-01T10:00:00Z"), ("b", "2023-04-01T10:00:00Z")):
        source = {
            "id": f"slack:day10:{key}", "source_type": "slack",
            "source_uri": f"https://example.org/{key}", "author": "Test Engineer",
            "title": "Cloud debate", "content": "Test Engineer supports Test Cloud.",
            "occurred_at": timestamp, "ingested_at": "2026-12-22T10:00:00Z",
        }
        records.append(source)
        triples.append({
            "subject": {"kind": "Person", "name": "Test Engineer"},
            "object": {"kind": "Technology", "name": "Test Cloud"},
            "predicate": "ADVOCATED_FOR", "evidence": source["content"],
            "source_record_id": source["id"], "source_uri": source["source_uri"],
            "event_time": timestamp, "extraction_model": "mock",
            "verification": "candidate_requires_semantic_review",
        })
    return {"records": records}, {"model": "mock", "records_processed": 2, "triples": triples}


class GraphStoreTests(unittest.TestCase):
    def setUp(self):
        self.snapshot, self.candidates = fixture()
        self.factory = MagicMock()
        self.driver = self.factory.return_value.__enter__.return_value
        self.session = self.driver.session.return_value.__enter__.return_value
        self.tx = MagicMock()
        self.session.execute_write.side_effect = lambda fn, *args: fn(self.tx, *args)

        def run(query, **params):
            result = MagicMock()
            result.single.return_value = {"id": params["id"]}
            return result
        self.tx.run.side_effect = run
        self.settings = GraphSettings.from_env({"NEO4J_PASSWORD": "secret"})

    def persist(self):
        return persist_batch(self.settings, self.snapshot, self.candidates, driver_factory=self.factory)

    def test_deduplicates_exact_observations_not_different_sources(self):
        self.candidates["triples"].append(copy.deepcopy(self.candidates["triples"][0]))
        records, observations = prepare_batch(self.snapshot, self.candidates)
        self.assertEqual(len(records), 2)
        self.assertEqual(len(observations), 2)

    def test_native_time_and_parameterized_write_transaction(self):
        self.assertEqual(self.persist(), ImportSummary(2, 2, 2))
        self.session.execute_write.assert_called_once()
        self.driver.session.assert_called_once_with(database="neo4j", default_access_mode="WRITE")
        calls = self.tx.run.call_args_list
        self.assertEqual(len(calls), 8)
        for call in calls:
            self.assertNotIn("Test Engineer", call.args[0])
            self.assertIn("$id", call.args[0])
        self.assertIsInstance(calls[0].kwargs["properties"]["occurred_at"], datetime)
        self.assertIsInstance(calls[-1].kwargs["properties"]["timestamp"], datetime)
        self.assertEqual(calls[-1].kwargs["properties"]["verification"], "candidate_requires_semantic_review")

    def test_missing_source_rejected_before_connector(self):
        self.candidates["triples"][0]["source_record_id"] = "slack:absent"
        with self.assertRaises(ValueError):
            self.persist()
        self.factory.assert_not_called()

    def test_altered_evidence_rejected_before_connector(self):
        self.candidates["triples"][0]["evidence"] = "unsupported claim"
        with self.assertRaises(ValueError):
            self.persist()
        self.factory.assert_not_called()

    def test_duplicate_source_id_rejected(self):
        self.snapshot["records"][1]["id"] = self.snapshot["records"][0]["id"]
        with self.assertRaises(ValueError):
            self.persist()
        self.factory.assert_not_called()

    def test_batch_metadata_mismatch(self):
        self.candidates["records_processed"] = 3
        with self.assertRaises(ValueError):
            self.persist()
        self.factory.assert_not_called()
        self.candidates["records_processed"] = 2
        self.candidates["model"] = "other"
        with self.assertRaises(ValueError):
            self.persist()

    def test_sources_without_candidates_are_preserved(self):
        self.candidates["triples"] = []
        self.assertEqual(self.persist(), ImportSummary(2, 0, 0))
        self.assertEqual(self.tx.run.call_count, 2)

    def test_conflict_aborts_transaction_and_closes_resources(self):
        result = MagicMock()
        result.single.return_value = None
        self.tx.run.side_effect = None
        self.tx.run.return_value = result
        with self.assertRaises(ValueError):
            self.persist()
        self.assertEqual(self.tx.run.call_count, 1)
        self.driver.session.return_value.__exit__.assert_called_once()
        self.factory.return_value.__exit__.assert_called_once()


@unittest.skipUnless(os.getenv("CHRONOGRAPH_NEO4J_TEST") == "1", "requires disposable Neo4j")
class LiveGraphStoreTests(unittest.TestCase):
    def test_replay_timestamps_and_atomic_conflict(self):
        settings = GraphSettings.from_env()
        initialize_schema(settings)
        snapshot, candidates = fixture()
        self.assertEqual(persist_batch(settings, snapshot, candidates), ImportSummary(2, 2, 2))
        self.assertEqual(persist_batch(settings, snapshot, candidates), ImportSummary(2, 2, 2))
        with open_driver(settings) as driver, driver.session(database=settings.database) as session:
            row = session.run("""
                MATCH (p:Person {name:'Test Engineer'})-[r:ADVOCATED_FOR]->(t:Technology {name:'Test Cloud'})
                MATCH (s:SourceRecord {id:r.source_record_id})
                RETURN count(r) AS edges, count(DISTINCT s) AS sources,
                    min(r.timestamp) AS earliest, max(r.timestamp) AS latest,
                    p.first_seen_at AS first, p.last_seen_at AS last
            """).single(strict=True)
            self.assertEqual(row["edges"], 2)
            self.assertEqual(row["sources"], 2)
            self.assertEqual(row["earliest"].to_native(), datetime(2023, 4, 1, 10, tzinfo=timezone.utc))
            self.assertEqual(row["latest"].to_native(), datetime(2023, 5, 1, 10, tzinfo=timezone.utc))
            self.assertEqual(row["first"], row["earliest"])
            self.assertEqual(row["last"], row["latest"])

        # An earlier-sorted new record would be written before a conflict.
        # Both must roll back, with no partial source record surviving.
        conflict = copy.deepcopy(snapshot)
        conflict["records"][0]["content"] += " Altered."
        new_source = {**snapshot["records"][0], "id": "slack:day10:0"}
        conflict["records"].append(new_source)
        graph = {**candidates, "records_processed": 3}
        with self.assertRaises(ValueError):
            persist_batch(settings, conflict, graph)
        with open_driver(settings) as driver, driver.session(database=settings.database) as session:
            row = session.run("MATCH (s:SourceRecord {id:$id}) RETURN count(s) AS n",
                              id=new_source["id"]).single(strict=True)
            self.assertEqual(row["n"], 0)
