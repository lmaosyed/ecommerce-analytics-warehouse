# NiFi Flow Setup

This project uses Apache NiFi for the ingestion layer and Apache Airflow for orchestration.

## Goal

NiFi watches a landing folder where the website or a manual uploader drops raw files. It validates the file names, moves them into the batch folder Airflow expects, and can optionally trigger the Airflow DAG by HTTP.

## Folder Contract

- Landing folder: `data/landing/latest`
- Airflow batch folder: `data/raw_batches/latest`

## Recommended NiFi Flow

1. `GetFile`
- Input Directory: `/opt/project/data/landing/latest`
- Keep Source File: `false`
- Polling Interval: `10 sec`

2. `UpdateAttribute`
- Add `batch_name=latest`
- Add `source_system=website_upload`

3. `RouteOnAttribute`
- Route `valid_files` when `${filename:toLower():endsWith('.csv'):or(${filename:toLower():endsWith('.json')})}`
- Route `invalid_files` for everything else

4. `PutFile`
- Directory: `/opt/project/data/raw_batches/latest`
- Conflict Resolution Strategy: `replace`

5. Optional `InvokeHTTP`
- Method: `POST`
- URL: `http://airflow-webserver:8080/api/v1/dags/ecommerce_warehouse_pipeline/dagRuns`
- Basic Auth: Airflow credentials
- Send JSON body to trigger the DAG after all expected files arrive

## Expected Olist Filenames

- `olist_customers_dataset.csv`
- `olist_orders_dataset.csv`
- `olist_order_items_dataset.csv`
- `olist_products_dataset.csv`
- optional: `product_category_name_translation.csv`

## Expected Online Retail Filename

- `data.csv`

## Notes

- NiFi is responsible only for ingestion and routing in this design.
- Airflow handles orchestration and warehouse loading.
- The Streamlit app can still be used as a user-facing upload and dashboard layer.
