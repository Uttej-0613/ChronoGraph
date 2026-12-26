import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.graph_connection import GraphSettings
from app.investigation_paths import (
    INVESTIGATION_PATHS_QUERY,
    MAX_DEPTH,
    InvestigationQuery,
    _materialize_path,
    find_investigation_paths,
    validate_investigation,
)

ENTITY_A = "entity:" + "a" * 64
ENTITY_B = "entity:" + "b" * 64
ENTITY_C = "entity:" + "c" * 64


def edge(identifier, timestamp, source_id, evidence="The source supports this link."):
    return {
        "predicate": "DISCUSSED_WITH",
        "relationship": {
            "id": identifier,
            "timestamp": datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc),
            "source_record_id": source_id,
            "evidence": evidence,
            "verification": "candidate_requires_semantic_review",
        },
        "source": {"id": source_id, "source_uri": "https://example.org/" + source_id,
                   "source_type": "slack"},
    }


def sample_row():
    return {
        "nodes": [
            {"id": ENTITY_A, "name": "Engineer A", "kind": "Person"},
            {"id": ENTITY_B, "name": "Architecture", "kind": "ArchitecturePattern"},
            {"id": ENTITY_C, "name": "GCP", "kind": "Technology"},
        ],
        "edges": [
            edge("relation:" + "1" * 64, "2023-04-12T04:30:00", "slack:1"),
            edge("relation:" + "2" * 64, "2023-04-13T04:30:00", "github:2"),
        ],
    }


class InvestigationValidationTests(unittest.TestCase):
    def test_accepts_valid_bounded_query_and_normalizes_utc(self):
        params = validate_investigation(InvestigationQuery(
            start_entity_id=ENTITY_A,
            max_depth=3,
            start_at=datetime.fromisoformat("2023-04-12T10:00:00+05:30"),
            limit=10,
        ))
        self.assertEqual(params["start_at"], datetime(2023, 4, 12, 4, 30, tzinfo=timezone.utc))
        self.assertEqual(params["max_depth"], 3)
        self.assertIn("DISCUSSED_WITH", params["predicates"])

    def test_rejects_invalid_ids_depth_limit_source_and_time(self):
        invalid = [
            InvestigationQuery(start_entity_id="Person:1"),
            InvestigationQuery(start_entity_id=ENTITY_A, max_depth=0),
            InvestigationQuery(start_entity_id=ENTITY_A, max_depth=MAX_DEPTH + 1),
            InvestigationQuery(start_entity_id=ENTITY_A, max_depth=True),
            InvestigationQuery(start_entity_id=ENTITY_A, limit=0),
            InvestigationQuery(start_entity_id=ENTITY_A, limit=True),
            InvestigationQuery(start_entity_id=ENTITY_A, source_type="unknown"),
            InvestigationQuery(start_entity_id=ENTITY_A, start_at=datetime(2023, 1, 1)),
            InvestigationQuery(start_entity_id=ENTITY_A,
                start_at=datetime(2023, 2, 1, tzinfo=timezone.utc),
                end_at=datetime(2023, 1, 1, tzinfo=timezone.utc)),
        ]
        for query in invalid:
            with self.subTest(query=query), self.assertRaises(ValueError):
                validate_investigation(query)

    def test_cypher_is_fixed_bounded_and_provenance_aware(self):
        self.assertIn("[rels*1..5]", INVESTIGATION_PATHS_QUERY)
        self.assertIn("single(m IN nodes(p)", INVESTIGATION_PATHS_QUERY)
        self.assertIn("source_record_id", INVESTIGATION_PATHS_QUERY)
        self.assertIn("$predicates", INVESTIGATION_PATHS_QUERY)
        self.assertIn("LIMIT $limit", INVESTIGATION_PATHS_QUERY)
        self.assertNotIn("$query_text", INVESTIGATION_PATHS_QUERY)


class InvestigationPathMaterializationTests(unittest.TestCase):
    def test_builds_ordered_path_with_evidence_and_sources(self):
        path = _materialize_path(sample_row(), max_depth=3)
        self.assertEqual(path.start_entity["name"], "Engineer A")
        self.assertEqual(path.end_entity["name"], "GCP")
        self.assertEqual(len(path.steps), 2)
        self.assertEqual(path.steps[0].source["id"], "slack:1")
        self.assertEqual(path.steps[1].source["id"], "github:2")
        self.assertEqual(path.steps[0].evidence, "The source supports this link.")

    def test_rejects_cycles_missing_provenance_and_non_chronological_edges(self):
        cyclic = sample_row()
        cyclic["nodes"][2] = dict(cyclic["nodes"][0])
        with self.assertRaises(ValueError):
            _materialize_path(cyclic, max_depth=3)

        missing_source = sample_row()
        missing_source["edges"][0]["source"]["id"] = "different-source"
        with self.assertRaises(ValueError):
            _materialize_path(missing_source, max_depth=3)

        reversed_time = sample_row()
        reversed_time["edges"][1]["relationship"]["timestamp"] = datetime(
            2023, 4, 11, tzinfo=timezone.utc)
        with self.assertRaises(ValueError):
            _materialize_path(reversed_time, max_depth=3)

    def test_rejects_paths_without_exact_evidence_or_with_naive_timestamps(self):
        no_quote = sample_row()
        no_quote["edges"][0]["relationship"]["evidence"] = ""
        with self.assertRaises(ValueError):
            _materialize_path(no_quote, max_depth=3)

        naive = sample_row()
        naive["edges"][0]["relationship"]["timestamp"] = datetime(2023, 4, 12)
        with self.assertRaises(ValueError):
            _materialize_path(naive, max_depth=3)


class InvestigationPathExecutionTests(unittest.TestCase):
    def setUp(self):
        self.factory = MagicMock()
        self.driver = self.factory.return_value.__enter__.return_value
        self.session = self.driver.session.return_value.__enter__.return_value
        self.settings = GraphSettings.from_env({"NEO4J_PASSWORD": "secret"})
        self.session.execute_read.return_value = [sample_row(), sample_row()]

    def test_uses_read_transaction_deduplicates_paths_and_preserves_provenance(self):
        result = find_investigation_paths(
            self.settings, InvestigationQuery(start_entity_id=ENTITY_A, limit=10),
            driver_factory=self.factory,
        )
        self.driver.session.assert_called_once_with(
            database="neo4j", default_access_mode="READ")
        self.session.execute_read.assert_called_once()
        self.assertEqual(len(result.paths), 1)
        self.assertEqual(result.paths[0].steps[0].source["id"], "slack:1")
        self.assertFalse(result.truncated_possible)

    def test_invalid_query_fails_before_opening_database(self):
        with self.assertRaises(ValueError):
            find_investigation_paths(
                self.settings, InvestigationQuery(start_entity_id="invalid"),
                driver_factory=self.factory,
            )
        self.factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
