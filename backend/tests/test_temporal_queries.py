import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.graph_connection import GraphSettings
from app.temporal_queries import (
    MAX_RESULTS, TEMPORAL_EVENTS_QUERY, TemporalQuery,
    query_temporal_events, validate_query,
)


class TemporalQueryValidationTests(unittest.TestCase):
    def test_normalizes_offsets_to_utc_and_uses_exclusive_end(self):
        params = validate_query(TemporalQuery(
            start_at=datetime.fromisoformat("2023-04-12T10:00:00+05:30"),
            end_at=datetime.fromisoformat("2023-04-13T10:00:00+05:30"),
            limit=25,
        ))
        self.assertEqual(params["start_at"], datetime(2023, 4, 12, 4, 30, tzinfo=timezone.utc))
        self.assertEqual(params["end_at"], datetime(2023, 4, 13, 4, 30, tzinfo=timezone.utc))
        self.assertEqual(params["limit"], 25)

    def test_rejects_naive_or_reversed_time_window(self):
        with self.assertRaises(ValueError):
            validate_query(TemporalQuery(start_at=datetime(2023, 1, 1)))
        with self.assertRaises(ValueError):
            validate_query(TemporalQuery(
                start_at=datetime(2023, 2, 1, tzinfo=timezone.utc),
                end_at=datetime(2023, 1, 1, tzinfo=timezone.utc),
            ))

    def test_rejects_bad_entity_source_and_limit(self):
        for query in (
            TemporalQuery(entity_id="Person:1"),
            TemporalQuery(source_type="unknown"),
            TemporalQuery(limit=0),
            TemporalQuery(limit=MAX_RESULTS + 1),
            TemporalQuery(limit=True),
        ):
            with self.subTest(query=query), self.assertRaises(ValueError):
                validate_query(query)

    def test_query_is_fixed_and_values_are_parameters(self):
        self.assertIn("type(r) IN $predicates", TEMPORAL_EVENTS_QUERY)
        self.assertIn("r.timestamp >= $start_at", TEMPORAL_EVENTS_QUERY)
        self.assertIn("r.timestamp < $end_at", TEMPORAL_EVENTS_QUERY)
        self.assertIn("LIMIT $limit", TEMPORAL_EVENTS_QUERY)
        self.assertNotIn("{entity_id}", TEMPORAL_EVENTS_QUERY)


class TemporalQueryExecutionTests(unittest.TestCase):
    def setUp(self):
        self.factory = MagicMock()
        self.driver = self.factory.return_value.__enter__.return_value
        self.session = self.driver.session.return_value.__enter__.return_value
        self.settings = GraphSettings.from_env({"NEO4J_PASSWORD": "secret"})
        self.row = {
            "subject": {"id": "entity:" + "a" * 64, "name": "Engineer A", "kind": "Person"},
            "object": {"id": "entity:" + "b" * 64, "name": "GCP", "kind": "Technology"},
            "relationship": {
                "id": "relation:" + "c" * 64,
                "timestamp": datetime(2023, 4, 12, 4, 30, tzinfo=timezone.utc),
                "evidence": "Engineer A supports GCP.",
                "verification": "candidate_requires_semantic_review",
            },
            "predicate": "ADVOCATED_FOR",
            "source": {"id": "slack:1", "source_uri": "https://example.org/1", "source_type": "slack"},
        }
        self.session.execute_read.return_value = [self.row]

    def test_read_only_session_and_cited_temporal_event(self):
        result = query_temporal_events(self.settings, TemporalQuery(limit=10), driver_factory=self.factory)
        self.driver.session.assert_called_once_with(database="neo4j", default_access_mode="READ")
        self.session.execute_read.assert_called_once()
        self.assertEqual(len(result.events), 1)
        event = result.events[0]
        self.assertEqual(event.timestamp, "2023-04-12T04:30:00Z")
        self.assertEqual(event.evidence, "Engineer A supports GCP.")
        self.assertEqual(event.source["id"], "slack:1")
        self.assertFalse(result.truncated_possible)

    def test_full_page_warns_that_more_results_may_exist(self):
        self.session.execute_read.return_value = [self.row, self.row]
        result = query_temporal_events(self.settings, TemporalQuery(limit=2), driver_factory=self.factory)
        self.assertTrue(result.truncated_possible)

    def test_invalid_query_fails_before_database_connection(self):
        with self.assertRaises(ValueError):
            query_temporal_events(self.settings, TemporalQuery(limit=9999), driver_factory=self.factory)
        self.factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
