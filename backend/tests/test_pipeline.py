import json
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app.pipeline import ROOT, run_pipeline, publish_snapshot, stage_source
from app.schemas import SourceType


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.exports = self.root / 'exports'
        shutil.copytree(ROOT / 'data' / 'exports', self.exports)
        self.out = self.root / 'out'
        self.now = datetime(2026, 12, 17, tzinfo=timezone.utc)

    def test_complete_snapshot(self):
        result = json.loads(run_pipeline(self.exports, self.out, self.now).read_text())
        self.assertEqual(result['counts'], {'slack': 2, 'github': 1, 'jira': 1})
        self.assertEqual(len(result['records']), 4)
        timestamps = [r['occurred_at'] for r in result['records']]
        self.assertEqual(timestamps, sorted(timestamps))
        self.assertEqual(result['duplicates'], 0)

    def test_retry_is_deterministic(self):
        path = run_pipeline(self.exports, self.out, self.now)
        before = path.read_bytes()
        run_pipeline(self.exports, self.out, self.now)
        self.assertEqual(path.read_bytes(), before)

    def test_invalid_source_does_not_replace_snapshot(self):
        path = run_pipeline(self.exports, self.out, self.now)
        before = path.read_bytes()
        (self.exports / 'jira.json').write_text('[{}]')
        with self.assertRaises(ValueError):
            run_pipeline(self.exports, self.out, self.now)
        self.assertEqual(path.read_bytes(), before)

    def test_missing_stage(self):
        stage = stage_source(SourceType.SLACK, self.exports, self.out, self.now)
        with self.assertRaises(ValueError):
            publish_snapshot([stage], self.out)
        self.assertFalse((self.out / 'snapshot.json').exists())

    def test_duplicate_count(self):
        path = self.exports / 'slack.json'
        rows = json.loads(path.read_text())
        path.write_text(json.dumps(rows + rows[:1]))
        result = json.loads(run_pipeline(self.exports, self.out, self.now).read_text())
        self.assertEqual(result['duplicates'], 1)
        self.assertEqual(len(result['records']), 4)
