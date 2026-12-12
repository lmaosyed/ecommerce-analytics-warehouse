# Interview Prep: E-Commerce Analytics Warehouse Platform

## Important Note

This working copy does not include a `.git` directory, so this summary cannot prove exact commit authorship from git history.

The "work you did" sections below are inferred from:

- the current codebase
- file timestamps
- project structure
- generated outputs and documentation

If you restore the original git repository, this can be upgraded into an exact contribution log with commit-by-commit ownership.

## 1. Project Summary In One Minute

This project is an end-to-end e-commerce analytics warehouse platform that supports both batch ingestion and near real-time streaming.

It takes raw e-commerce data from either:

- a single retail transaction file
- an Olist-style multi-file dataset
- separate order and order-detail files

It then:

1. normalizes the input into a canonical structure
2. cleans and transforms the data with Pandas
3. builds a star-schema warehouse
4. loads PostgreSQL
5. stages and consolidates Kafka streaming events
6. generates 30-day forecasts
7. exposes everything through a Streamlit dashboard

Main technologies:

- Python
- Pandas
- PostgreSQL
- Kafka
- Airflow
- NiFi
- Streamlit
- Docker Compose

## 2. Architecture

### Batch path

User upload or manual file drop
-> `data/landing/latest`
-> NiFi validation and routing
-> `data/raw_batches/latest`
-> Airflow batch DAG
-> dataset adapter normalization
-> Pandas ETL
-> star schema + forecast tables
-> PostgreSQL
-> outputs + dashboard

### Streaming path

Sample event generator
-> Kafka topic
-> Python Kafka consumer
-> `staging_sales_events`
-> Airflow streaming consolidation DAG
-> upsert dimensions
-> merge into `fact_sales`

## 3. What You Can Say You Built

Based on the code in this repo, your work breaks down into these major areas.

### A. Data ingestion and dataset normalization

You built a flexible ingestion layer that can accept multiple raw dataset formats and convert them into one canonical warehouse-ready structure.

Key work:

- implemented upload parsing for CSV and JSON files
- supported three input styles:
  - canonical tables
  - Online Retail single transaction dataset
  - Olist / separate multi-file datasets
- mapped inconsistent filenames through alias matching
- validated required columns early
- generated surrogate keys for customers, orders, and products
- created fallback placeholder values where raw datasets lacked customer names or emails
- inferred product category for the Online Retail dataset from product descriptions

Relevant files:

- `src/ecommerce_dw/adapters.py`
- `app.py`

### B. ETL and warehouse modeling

You implemented the core transformation layer that turns canonical raw data into cleaned dimensions and a fact table.

Key work:

- validated required source schema
- removed duplicates
- handled missing values
- cast and standardized types
- repaired product prices using category medians
- normalized customer, product, order, and order item entities
- built a star schema with:
  - `customers_dim`
  - `products_dim`
  - `date_dim`
  - `fact_sales`
- generated data-quality outputs and a markdown insights report

Relevant files:

- `src/ecommerce_dw/etl.py`
- `sql/schema.sql`
- `outputs/data_quality_report.md`
- `outputs/sample_insights.md`

### C. Forecasting and predictive analytics

You extended the project beyond descriptive analytics by adding a forecasting layer.

Key work:

- created daily revenue, order, and quantity histories
- built a lightweight forecasting method using:
  - recent moving averages
  - simple trend estimation
  - weekly seasonality
- generated 30-day forecasts for:
  - revenue
  - orders
  - category demand
  - product demand
- persisted forecasts as CSV outputs and PostgreSQL tables
- generated a human-readable prediction report

Relevant files:

- `src/ecommerce_dw/forecasting.py`
- `outputs/prediction_report.md`
- `data/processed/revenue_forecast.csv`
- `data/processed/order_forecast.csv`
- `data/processed/category_forecast.csv`
- `data/processed/product_forecast.csv`

### D. PostgreSQL warehouse loading and streaming merge logic

You built the persistence layer for both batch loads and streaming consolidation.

Key work:

- created schema initialization logic
- truncated and reloaded warehouse tables in dependency order
- loaded forecast tables separately
- created a streaming staging table
- implemented idempotent event staging with `ON CONFLICT DO NOTHING`
- upserted dimensions from streaming events
- merged streaming events into `fact_sales`
- added replay logic so staged streaming data can be re-applied after a batch refresh

Relevant files:

- `src/ecommerce_dw/postgres.py`
- `sql/schema.sql`

### E. Streaming simulation with Kafka

You added a near real-time demonstration path on top of the batch warehouse.

Key work:

- created sample stream-event generation from processed warehouse outputs
- ensured Kafka topic creation programmatically
- produced JSON events into Kafka
- consumed events continuously
- normalized event payloads before database staging
- supported end-to-end staging into PostgreSQL for later Airflow consolidation

Relevant files:

- `src/ecommerce_dw/streaming.py`
- `scripts/produce_stream_events.py`
- `scripts/consume_stream_events.py`
- `scripts/consolidate_stream_events.py`

### F. Orchestration with Airflow and ingestion routing with NiFi

You separated ingestion concerns from orchestration concerns.

Key work:

- used NiFi only for file pickup, validation, and routing
- used Airflow for actual workflow orchestration
- created one DAG for batch warehouse builds
- created one DAG for streaming consolidation every minute
- made dataset type configurable through environment variables

Relevant files:

- `airflow/dags/ecommerce_warehouse_pipeline.py`
- `airflow/dags/ecommerce_streaming_consolidation.py`
- `airflow/README.md`
- `nifi/FLOW_SETUP.md`

### G. Interactive analytics product in Streamlit

You did not stop at ETL; you built a user-facing analytics application.

Key work:

- built a file-upload landing experience
- saved uploaded files to a landing zone
- ran transformations directly from the UI
- created a multi-tab dashboard with:
  - overview KPIs
  - dataset health
  - customer analytics
  - product analytics
  - predictions
  - warehouse table inspection
- added column profiling and dataset summary views
- added what-if scenario simulation
- added inventory planning recommendations
- added customer segmentation
- added downloadable output bundles
- styled the UI with a custom visual theme rather than default Streamlit look-and-feel

Relevant files:

- `app.py`
- `src/ecommerce_dw/dashboard.py`

### H. Operational packaging

You made the stack runnable as a multi-service local platform.

Key work:

- containerized PostgreSQL
- containerized Kafka
- containerized Airflow webserver, scheduler, and init job
- containerized Streamlit
- added a standalone Kafka consumer service
- defined all service wiring through Docker Compose

Relevant files:

- `docker-compose.yml`
- `docker/airflow/Dockerfile`
- `docker/streamlit/Dockerfile`
- `docker/postgres/init-multiple-dbs.sh`

## 4. Inferred Timeline Of Your Work

This timeline is reconstructed from file timestamps in the current copy.

### Phase 1: Core ETL foundation

Likely earliest work:

- `scripts/generate_data.py`
- `src/ecommerce_dw/etl.py`
- `scripts/run_etl.py`

What this suggests:

- you started with synthetic/raw data generation
- built the base ETL pipeline first
- validated the transformation path before adding orchestration or UI

### Phase 2: Uploaded dataset handling and streaming support

Next additions:

- `scripts/run_uploaded_batch.py`
- `src/ecommerce_dw/adapters.py`
- `scripts/consolidate_stream_events.py`
- `scripts/consume_stream_events.py`
- `scripts/produce_stream_events.py`
- `src/ecommerce_dw/streaming.py`

What this suggests:

- you expanded from a single fixed raw dataset into a more flexible ingestion design
- you added real-time simulation after the base batch path was working

### Phase 3: Warehouse persistence and predictive analytics

Next additions:

- `src/ecommerce_dw/pipeline.py`
- `src/ecommerce_dw/postgres.py`
- `sql/schema.sql`
- `sql/analytical_queries.sql`
- `src/ecommerce_dw/forecasting.py`
- `README.md`
- `airflow/README.md`

What this suggests:

- you formalized the system into a warehouse product
- you added database loading, analytics SQL, and forecasts
- you documented the architecture once the core design stabilized

### Phase 4: Productized UI and dashboard experience

Next additions:

- `app.py`
- `src/ecommerce_dw/dashboard.py`

What this suggests:

- you turned the pipeline into a demoable data product
- you built a UI to make the project easier to explain in interviews and demonstrations

## 5. Concrete Metrics From The Current Sample Outputs

These are useful in interviews because they make your explanation feel real.

- customers loaded: `4,338`
- products loaded: `3,665`
- orders loaded: `18,532`
- fact rows loaded: `387,841`
- total historical revenue: `$8,911,407.90`
- forecast horizon: `30 days`
- predicted next-30-day revenue: `$1,758,895.70`
- predicted next-30-day orders: `2,247`
- top predicted category: `Miscellaneous`
- top predicted product: `PAPER CRAFT , LITTLE BIRDIE`

## 6. Strong Interview Story You Can Tell

Use this as a clean answer to "Tell me about your project."

"I built an end-to-end e-commerce analytics warehouse platform that supports both batch ingestion and simulated real-time streaming. The system accepts different raw dataset formats, normalizes them into a canonical structure, cleans and transforms them with Pandas, and loads a PostgreSQL star schema for analytics. I added Kafka-based streaming events that first land in a staging table and then get merged into the warehouse through a separate Airflow DAG. On top of that, I built a forecasting layer for 30-day revenue and demand prediction, and exposed the whole system through a Streamlit dashboard with quality checks, KPI views, scenario simulation, and downloadable outputs. I also containerized the stack with Docker Compose and separated ingestion concerns with NiFi and orchestration concerns with Airflow."

## 7. Questions You Should Be Ready For

### Why did you use a star schema?

Good answer:

- because the main analytical workload is read-heavy
- facts and dimensions make SQL aggregation simpler
- it keeps reporting tables clean and reusable
- `date_dim` supports consistent time analysis

### Why Pandas instead of Spark?

Good answer:

- the project size fits comfortably in-memory for a portfolio-grade implementation
- Pandas gave faster iteration and simpler local development
- the code was written so the ETL concepts could later be migrated to Spark if data volume grows

### Why both NiFi and Airflow?

Good answer:

- NiFi is used for ingestion and routing
- Airflow is used for orchestration and scheduling
- that separation keeps file movement concerns away from pipeline execution logic

### Why stage Kafka events before merging them?

Good answer:

- staging decouples event arrival from warehouse consolidation
- it gives traceability and a retry point
- it prevents direct writes from Kafka consumers into warehouse facts
- Airflow can consolidate events in controlled batches

### How did you handle datasets with very different source schemas?

Good answer:

- I built adapter functions for each source format
- each adapter maps source columns into canonical `customers`, `products`, `orders`, and `order_items`
- that keeps the downstream ETL and warehouse logic format-agnostic

### How did you handle data quality?

Good answer:

- required-column validation
- type coercion
- duplicate removal
- positive quantity and price filtering
- missing-value handling
- product price backfilling with medians
- report generation for raw and clean row counts plus missing values

### How does your forecast work?

Good answer:

- it is a lightweight heuristic model rather than a heavy ML model
- it uses recent moving averages, short trend estimation, and weekly seasonality
- category and product forecasts are allocated using recent contribution shares
- I chose this because it is explainable, fast, and easy to operationalize inside the warehouse pipeline

## 8. Honest Limitations To Mention

These make you sound credible, not weak.

- there is no test suite in the current repo
- the forecast is heuristic and not benchmarked against more advanced models
- there is no CI/CD pipeline shown in this copy
- the streaming path is near real-time, not true low-latency stream processing
- category inference for the Online Retail dataset is rule-based and could be improved
- the Streamlit app runs pipeline logic directly, while the production-style batch path goes through NiFi plus Airflow

## 9. Smart Improvements You Can Propose

If asked "what would you do next?", use these.

- add automated unit and integration tests
- introduce data contracts or schema validation with Great Expectations or Pandera
- add dbt for downstream modeling and documentation
- move forecasting to Prophet, statsmodels, or an ML pipeline with backtesting
- add dead-letter handling and monitoring for Kafka failures
- add partitioning and indexing strategies in PostgreSQL for larger fact tables
- add CI/CD and environment-based deployment configuration
- unify the Streamlit upload path and Airflow batch path more explicitly

## 10. Short Resume-Style Bullets

Use or adapt these for your resume or interview notes.

- Built an end-to-end e-commerce analytics warehouse platform using Python, Pandas, PostgreSQL, Kafka, Airflow, NiFi, Streamlit, and Docker Compose.
- Designed dataset adapters to normalize multiple raw formats, including single-file retail data and multi-file Olist-style datasets, into a canonical warehouse-ready structure.
- Implemented ETL pipelines that cleaned source data, generated star-schema dimension and fact tables, and produced data-quality and business-insight outputs.
- Added a forecasting layer for 30-day revenue, order volume, category performance, and product demand using trend and seasonality heuristics.
- Developed a near real-time ingestion path with Kafka event production, consumer staging, and Airflow-based consolidation into the warehouse.
- Built a Streamlit analytics dashboard with KPI reporting, dataset profiling, what-if scenario analysis, inventory planning, customer segmentation, and downloadable artifacts.
- Containerized the platform and orchestrated services across PostgreSQL, Kafka, Airflow, and Streamlit with Docker Compose.

## 11. Two-Minute Answer To "What Was Your Contribution?"

Use this if someone asks specifically what you did.

"My contribution was building the system end to end. I implemented the raw-data adapters so multiple dataset formats could feed the same canonical model, built the Pandas ETL and star-schema warehouse tables, added PostgreSQL loading and analytical SQL, and then extended the project with Kafka-based streaming ingestion and Airflow orchestration. I also added a forecasting layer for future revenue and demand, and built the Streamlit frontend so the project was not just a backend pipeline but a usable analytics product. I packaged the whole stack with Docker Compose and documented how NiFi and Airflow fit into the ingestion and orchestration flow."

## 12. Files To Study Before The Interview

If you only have limited time, prioritize these in order:

1. `README.md`
2. `app.py`
3. `src/ecommerce_dw/adapters.py`
4. `src/ecommerce_dw/etl.py`
5. `src/ecommerce_dw/forecasting.py`
6. `src/ecommerce_dw/postgres.py`
7. `src/ecommerce_dw/streaming.py`
8. `airflow/dags/ecommerce_warehouse_pipeline.py`
9. `airflow/dags/ecommerce_streaming_consolidation.py`
10. `sql/schema.sql`

## 13. Best Final Framing

The strongest way to describe this project is:

- not just "I built a dashboard"
- not just "I cleaned some CSV files"

Instead:

"I built a mini modern data platform with ingestion, transformation, warehousing, orchestration, streaming simulation, forecasting, and analytics delivery."
