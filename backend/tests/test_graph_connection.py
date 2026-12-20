import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, patch

from app.graph_cli import main
from app.graph_connection import GraphConfigurationError, GraphSettings, check_connection


class GraphSettingsTests(unittest.TestCase):
    def test_defaults_and_redacted_password(self):
        settings = GraphSettings.from_env({"NEO4J_PASSWORD": "private-password"})
        self.assertEqual(settings.uri, "bolt://127.0.0.1:7687")
        self.assertEqual(settings.user, "neo4j")
        self.assertEqual(settings.database, "neo4j")
        self.assertNotIn("private-password", repr(settings))

    def test_explicit_settings(self):
        settings = GraphSettings.from_env({
            "NEO4J_URI": "neo4j+s://example.org:7687",
            "NEO4J_USER": "analyst",
            "NEO4J_PASSWORD": "private-password",
            "NEO4J_DATABASE": "history",
        })
        self.assertEqual(settings.database, "history")
        self.assertEqual(settings.user, "analyst")

    def test_required_fields(self):
        for env in ({}, {"NEO4J_PASSWORD": " "},
                    {"NEO4J_PASSWORD": "x", "NEO4J_USER": ""},
                    {"NEO4J_PASSWORD": "x", "NEO4J_DATABASE": ""}):
            with self.subTest(env=env), self.assertRaises(GraphConfigurationError):
                GraphSettings.from_env(env)

    def test_reject_unsafe_or_malformed_uris(self):
        for uri in ("http://example.org", "bolt://u:secret@example.org", "bolt://",
                    "bolt://example.org:99999", "bolt://[", "bolt://example.org/path",
                    "bolt://example.org?x=1", "bolt://exa mple.org", "bolt://host:0"):
            with self.subTest(uri=uri), self.assertRaises(GraphConfigurationError) as error:
                GraphSettings.from_env({"NEO4J_URI": uri, "NEO4J_PASSWORD": "x"})
            self.assertNotIn("secret", str(error.exception))


class GraphConnectionTests(unittest.TestCase):
    def setUp(self):
        self.settings = GraphSettings.from_env({"NEO4J_PASSWORD": "x", "NEO4J_DATABASE": "history"})
        self.factory = MagicMock()
        self.driver = self.factory.return_value.__enter__.return_value
        self.session = self.driver.session.return_value.__enter__.return_value
        self.result = self.session.run.return_value
        self.result.single.return_value = {"ready": 1}

    def test_probe_uses_selected_database_and_releases_resources(self):
        check_connection(self.settings, driver_factory=self.factory)
        self.factory.assert_called_once_with(self.settings)
        self.driver.verify_connectivity.assert_called_once_with()
        self.driver.session.assert_called_once_with(database="history", default_access_mode="READ")
        self.session.run.assert_called_once_with("RETURN 1 AS ready")
        self.result.single.assert_called_once_with(strict=True)
        self.result.consume.assert_called_once_with()
        self.driver.session.return_value.__exit__.assert_called_once()
        self.factory.return_value.__exit__.assert_called_once()

    def test_driver_closed_after_connect_failure(self):
        self.driver.verify_connectivity.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            check_connection(self.settings, driver_factory=self.factory)
        self.factory.return_value.__exit__.assert_called_once()
        self.driver.session.assert_not_called()

    def test_session_and_driver_closed_after_query_failure(self):
        self.session.run.side_effect = RuntimeError("query failed")
        with self.assertRaises(RuntimeError):
            check_connection(self.settings, driver_factory=self.factory)
        self.driver.session.return_value.__exit__.assert_called_once()
        self.factory.return_value.__exit__.assert_called_once()

    def test_unexpected_probe_result_rejected(self):
        self.result.single.return_value = {"ready": 0}
        with self.assertRaises(RuntimeError):
            check_connection(self.settings, driver_factory=self.factory)


class GraphCLITests(unittest.TestCase):
    def test_missing_password_does_not_connect(self):
        with patch.dict("os.environ", {}, clear=True), patch("app.graph_cli.check_connection") as probe:
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(), 2)
            probe.assert_not_called()

    def test_success(self):
        with patch.dict("os.environ", {"NEO4J_PASSWORD": "secret"}, clear=True):
            with patch("app.graph_cli.check_connection"), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(), 0)
                self.assertIn("read-only query succeeded", output.getvalue())

    def test_connection_error_does_not_leak_secrets(self):
        with patch.dict("os.environ", {"NEO4J_PASSWORD": "secret"}, clear=True):
            with patch("app.graph_cli.check_connection", side_effect=RuntimeError("secret")), redirect_stderr(io.StringIO()) as output:
                self.assertEqual(main(), 1)
                self.assertNotIn("secret", output.getvalue())

    def test_missing_driver(self):
        with patch.dict("os.environ", {"NEO4J_PASSWORD": "secret"}, clear=True):
            with patch("app.graph_cli.check_connection", side_effect=ImportError("neo4j")), redirect_stderr(io.StringIO()) as output:
                self.assertEqual(main(), 2)
                self.assertIn("driver missing", output.getvalue())
