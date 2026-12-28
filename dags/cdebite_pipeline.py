"""
CDEBite daily pipeline.

    extract_supabase ─┐
                      ├─> load_redshift ─> dbt_build (models + tests)
    extract_s3 ───────┘

Design (each point is a brief requirement):
- The DAG is THIN: every task just runs a module from the `cdebite` package, so the
  same code runs locally, in tests and here. Business logic never lives in the DAG.
- Idempotency: every step is rerun-safe (watermarks/manifests saved after writes,
  TRUNCATE+COPY, dbt rebuilds). max_active_runs=1 stops two runs racing on state.
- Incremental: the extractors only move new/changed data (watermark + ETag manifest).
- Retries: 2 retries with exponential backoff for flaky networks/APIs.
- Alerts: on_failure_callback posts to Slack if SLACK_WEBHOOK_URL is set, and always logs.
- Testing: dbt build runs every dbt test; a failing test fails the task.

The pipeline code runs in its own virtualenv (/opt/pipeline) so its libraries
(pandas, SQLAlchemy 2, dbt) never conflict with Airflow's own dependencies.
Docs: https://airflow.apache.org/docs/apache-airflow/stable/tutorial/fundamentals.html
"""

import json
import logging
import os
import urllib.request
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

log = logging.getLogger(__name__)

PIPELINE_PYTHON = os.getenv("PIPELINE_PYTHON", "/opt/pipeline/bin/python")


def notify_failure(context) -> None:
    """Failure alert: log it, and post to Slack when a webhook is configured."""
    ti = context.get("task_instance")
    dag_run = context.get("dag_run")
    message = (f":red_circle: CDEBite pipeline failed\n"
               f"DAG: {getattr(ti, 'dag_id', '?')}  Task: {getattr(ti, 'task_id', '?')}\n"
               f"Run: {getattr(dag_run, 'run_id', '?')}  Try: {getattr(ti, 'try_number', '?')}")
    log.error(message)
    webhook = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook:
        return
    try:
        req = urllib.request.Request(webhook, data=json.dumps({"text": message}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
    except Exception:  # an alert must never crash the scheduler
        log.exception("Could not send Slack alert")


default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "execution_timeout": timedelta(hours=1),
    "on_failure_callback": notify_failure,
}

with DAG(
    dag_id="cdebite_pipeline",
    description="Extract (Supabase, S3) -> raw S3 -> Redshift -> dbt models + tests",
    schedule="@daily",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["cdebite", "elt"],
) as dag:

    extract_supabase = BashOperator(
        task_id="extract_supabase",
        bash_command=f"{PIPELINE_PYTHON} -m cdebite.extract.supabase_extractor",
    )

    extract_s3 = BashOperator(
        task_id="extract_s3",
        bash_command=f"{PIPELINE_PYTHON} -m cdebite.extract.s3_extractor",
    )

    load_redshift = BashOperator(
        task_id="load_redshift",
        bash_command=f"{PIPELINE_PYTHON} -m cdebite.load.redshift_loader",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{PIPELINE_PYTHON} -m cdebite.transform.run_dbt build",
    )

    [extract_supabase, extract_s3] >> load_redshift >> dbt_build
