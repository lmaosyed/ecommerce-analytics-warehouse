# Airflow Integration

This project now uses two Airflow DAGs:

- `airflow/dags/ecommerce_warehouse_pipeline.py`
- `airflow/dags/ecommerce_streaming_consolidation.py`

## Batch DAG

- reads files from `data/raw_batches/latest`
- normalizes the uploaded dataset into the warehouse's canonical schema
- runs the Pandas ETL transformation
- generates prediction outputs for future revenue, orders, categories, and product demand
- writes processed outputs into `data/processed`
- writes insight reports into `outputs`
- loads the star schema into PostgreSQL
- loads forecast tables into PostgreSQL
- reapplies any staged Kafka events on top of the refreshed warehouse

## Prediction Layer

The batch DAG also creates the predictive analytics layer:

- `analytics_dw.revenue_forecast`
- `analytics_dw.order_forecast`
- `analytics_dw.category_forecast`
- `analytics_dw.product_forecast`

These tables are used by the dashboard's `Predictions` tab and by the forecast SQL queries.

## Streaming DAG

- reads unprocessed rows from `analytics_dw.staging_sales_events`
- upserts customers, products, and dates
- merges live transactions into `analytics_dw.fact_sales`
- marks the staged events as processed

## Dataset Type

The DAG reads the dataset type from the `ECOMMERCE_DATASET_TYPE` environment variable.

Examples:

- `online_retail`
- `olist`

If the variable is not set, the DAG defaults to `online_retail`.

## Streaming Schedule

The streaming DAG is configured to run every minute so the project can demonstrate near real-time consolidation of Kafka events into the warehouse.
