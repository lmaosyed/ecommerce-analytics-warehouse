# E-Commerce Analytics Warehouse

Build a reproducible retail analytics pipeline from raw records to a PostgreSQL star schema and dashboards.

**Stack:** Python 3.12, pandas, PostgreSQL, Streamlit, Kafka, Airflow, NiFi.

## What you can explore

- Synthetic data generator for a reproducible fresh-clone demonstration.
- Cleaning, quality reports, dimension tables, sales facts, and forecasting outputs.
- Optional PostgreSQL loading, Kafka streaming, Airflow scheduling, and NiFi ingestion.

## Quick start

Run from the repository root. Python commands assume Python 3.12; JavaScript projects use Node.js 24. On Windows, activate virtual environments with `.venv\Scripts\activate`.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/generate_data.py
python scripts/run_etl.py --skip-load
```

Run streamlit run app.py to open the dashboard; PostgreSQL is needed for database-backed views.

## How it works

Raw batch or Kafka event → validation and transformation → dimension/fact tables → analytics and forecasts.

`src/ecommerce_dw/` contains transformations, forecasting, loading, and streaming; `scripts/` exposes CLI tasks; `sql/` defines the warehouse; `airflow/dags/` orchestrates jobs; `app.py` is the dashboard.

## Validate changes

```sh
python scripts/generate_data.py
python scripts/run_etl.py --skip-load
python -m compileall -q src scripts airflow
```

See [verification notes](docs/VERIFICATION.md) for the checks performed and their boundaries.

## Scope and limitations

The default generator creates synthetic customers and transactions. Configure PGHOST, PGPORT, PGDATABASE, PGUSER, and PGPASSWORD, then omit --skip-load to load PostgreSQL. Kafka/Airflow/NiFi are optional integration paths and need their own runtime checks. The Compose credentials are local demo defaults.

Local credentials, personal records, uploads, recordings, and generated model/data files are excluded. See [security notes](SECURITY.md) and [contributing](CONTRIBUTING.md).
