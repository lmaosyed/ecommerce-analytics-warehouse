from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys

from airflow.decorators import dag, task

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.postgres import consolidate_stream_events


@dag(
    dag_id="ecommerce_streaming_consolidation",
    start_date=datetime(2026, 1, 1),
    schedule="*/1 * * * *",
    catchup=False,
    tags=["ecommerce", "warehouse", "postgres", "kafka", "streaming"],
    description="Consumes staged Kafka transaction events from PostgreSQL staging into the analytics warehouse every minute.",
)
def ecommerce_streaming_consolidation():
    @task
    def consolidate() -> dict:
        settings = Settings.load()
        return consolidate_stream_events(settings)

    consolidate()


dag = ecommerce_streaming_consolidation()
