"""Offline ingestion tasks shared by the CLI and Airflow DAG."""
import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .ingestion import IngestionResult, ingest
from .schemas import SourceRecord, SourceType

ROOT = Path(__file__).resolve().parents[2]
NAMESPACES = {SourceType.SLACK: 'demo/architecture', SourceType.GITHUB: 'demo/platform', SourceType.JIRA: 'demo/platform'}


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.stage-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def stage_source(source: SourceType, input_dir: Path, output_dir: Path, when: datetime) -> Path:
    rows = json.loads((input_dir / f'{source.value}.json').read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('export must be a JSON array')
    result = ingest(source, NAMESPACES[source], rows, when)
    if result.rejected:
        raise ValueError(f'{source.value}: {len(result.rejected)} rejected rows; snapshot not published')
    path = output_dir / f'{source.value}-normalized.json'
    atomic_json(path, result.model_dump(mode='json'))
    return path


def publish_snapshot(staged: list[Path], output_dir: Path) -> Path:
    expected = {f'{source.value}-normalized.json' for source in SourceType}
    if len(staged) != len(expected) or {p.name for p in staged} != expected:
        raise ValueError('all three source stages required')
    records: dict[str, SourceRecord] = {}
    counts = {}
    duplicates = 0
    for path in staged:
        batch = IngestionResult.model_validate_json(path.read_text(encoding='utf-8'))
        source = SourceType(path.name.removesuffix('-normalized.json'))
        if batch.rejected or batch.duplicates < 0:
            raise ValueError('invalid stage')
        counts[source.value] = len(batch.records)
        duplicates += batch.duplicates
        for record in batch.records:
            if record.source_type != source or record.id in records:
                raise ValueError('invalid source or repeated record ID')
            records[record.id] = record
    ordered = sorted(records.values(), key=lambda r: (r.occurred_at, r.id))
    final = output_dir / 'snapshot.json'
    atomic_json(final, {'counts': counts, 'duplicates': duplicates,
                        'records': [r.model_dump(mode='json') for r in ordered]})
    return final


def run_pipeline(input_dir: Path, output_dir: Path, when: datetime | None = None) -> Path:
    when = when or datetime.now(timezone.utc)
    stages = [stage_source(source, input_dir, output_dir, when) for source in SourceType]
    return publish_snapshot(stages, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'data' / 'exports')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts' / 'offline')
    args = parser.parse_args()
    print(run_pipeline(args.input, args.output))


if __name__ == '__main__':
    main()
