"""Airflow 2.10.5. The ML container owns the model dependencies."""

import json
from datetime import UTC, datetime
from urllib.request import Request, urlopen

from airflow.decorators import dag, task
from airflow.operators.python import get_current_context


@dag(
    dag_id="finguard_weekly",
    start_date=datetime(2025, 1, 1, tzinfo=UTC),
    schedule="@weekly",
    catchup=False,
    max_active_runs=1,
)
def workflow():
    @task(retries=2)
    def train_candidate():
        stamp = get_current_context()["ds_nodash"]
        req = Request("http://ml:8000/candidate/" + stamp, method="POST")
        with urlopen(req, timeout=120) as response:
            return json.load(response)

    @task
    def compare(report):
        print(json.dumps(report, indent=2))
        return "Manual validation required" if report["eligible"] else "Keep baseline"

    compare(train_candidate())


workflow()
