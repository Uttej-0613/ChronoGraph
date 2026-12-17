"""Daily synthetic history snapshot. No credentials or evidence in XComs."""
import os
import sys
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import pendulum
from airflow.decorators import dag, task
from airflow.operators.python import get_current_context

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from app.pipeline import publish_snapshot, stage_source
from app.schemas import SourceType


def run_directory(context):
    run_key = sha256(context['run_id'].encode()).hexdigest()
    return Path(os.getenv('CHRONOGRAPH_ARTIFACTS', str(ROOT / 'artifacts' / 'airflow'))) / run_key


@dag(dag_id='chronograph_mock_ingestion', start_date=pendulum.datetime(2026, 1, 1, tz='UTC'),
     schedule='@daily', catchup=False, max_active_runs=1,
     default_args={'retries': 1, 'retry_delay': timedelta(minutes=1), 'execution_timeout': timedelta(minutes=5)},
     tags=['chronograph', 'mock'])
def chronograph_ingestion():
    @task
    def collect(source):
        context = get_current_context()
        path = stage_source(SourceType(source), ROOT / 'data' / 'exports',
                            run_directory(context), context['dag_run'].start_date)
        return str(path)

    @task
    def merge(slack, github, jira):
        directory = run_directory(get_current_context())
        return str(publish_snapshot([Path(slack), Path(github), Path(jira)], directory))

    slack = collect.override(task_id='ingest_slack')('slack')
    github = collect.override(task_id='ingest_github')('github')
    jira = collect.override(task_id='ingest_jira')('jira')
    merge(slack, github, jira)


workflow = chronograph_ingestion()
