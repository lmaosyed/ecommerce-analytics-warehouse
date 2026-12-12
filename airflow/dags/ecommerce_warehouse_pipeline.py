from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import sys

from airflow.decorators import dag, task

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.pipeline import run_pipeline_from_directory


@dag(
    dag_id="ecommerce_warehouse_pipeline",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    tags=["ecommerce", "warehouse", "postgres", "pandas", "batch", "forecasting"],
    description="Normalizes uploaded files, builds the warehouse, loads PostgreSQL, reapplies Kafka events, and stores forecast tables.",
)
def ecommerce_warehouse_pipeline():
    @task
    def process_latest_upload_and_forecast() -> dict:
        settings = Settings.load()
        input_dir = settings.base_dir / "data" / "raw_batches" / "latest"
        processed_dir = settings.base_dir / "data" / "processed"
        output_dir = settings.base_dir / "outputs"
        dataset_type = os.getenv("ECOMMERCE_DATASET_TYPE", "online_retail")

        pipeline_run = run_pipeline_from_directory(
            dataset_type=dataset_type,
            input_dir=input_dir,
            processed_dir=processed_dir,
            output_dir=output_dir,
            load_to_postgres=True,
            settings=settings,
        )

        return {
            "dataset": pipeline_run.uploaded_dataset.source_name,
            "orders": int(pipeline_run.result.fact_sales["order_id"].nunique()),
            "revenue": float(pipeline_run.result.fact_sales["revenue"].sum()),
            "predicted_next_30_day_revenue": float(pipeline_run.forecast.summary["predicted_revenue"]),
            "predicted_next_30_day_orders": int(pipeline_run.forecast.summary["predicted_orders"]),
            "best_predicted_category": pipeline_run.forecast.summary["best_category"],
            "best_predicted_product": pipeline_run.forecast.summary["best_product"],
            "processed_dir": str(processed_dir),
            "output_dir": str(output_dir),
        }

    process_latest_upload_and_forecast()


dag = ecommerce_warehouse_pipeline()
