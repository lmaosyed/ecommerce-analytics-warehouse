from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from ecommerce_dw.config import Settings
from ecommerce_dw.forecasting import ForecastResult

try:
    import psycopg

    PSYCOPG_VERSION = 3
except ImportError:  # pragma: no cover
    try:
        import psycopg2 as psycopg

        PSYCOPG_VERSION = 2
    except ImportError:  # pragma: no cover
        psycopg = None
        PSYCOPG_VERSION = 0


TABLE_LOAD_ORDER = [
    "customers_dim",
    "products_dim",
    "date_dim",
    "fact_sales",
]


def connect(settings: Settings):
    if PSYCOPG_VERSION == 0:
        raise RuntimeError(
            "No PostgreSQL driver is installed. Install 'psycopg[binary]' to run the warehouse load."
        )
    if PSYCOPG_VERSION == 3:
        return psycopg.connect(
            host=settings.db_host,
            port=settings.db_port,
            dbname=settings.db_name,
            user=settings.db_user,
            password=settings.db_password,
        )
    return psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


def _execute(cursor, statement: str, params: Optional[tuple] = None) -> None:
    cursor.execute(statement, params or ())


def _execute_many(cursor, statement: str, rows: Iterable[tuple]) -> None:
    if PSYCOPG_VERSION == 3:
        cursor.executemany(statement, rows)
    else:  # pragma: no cover
        cursor.executemany(statement, rows)


def initialize_schema(connection, schema_path: Path, schema_name: str) -> None:
    sql = schema_path.read_text(encoding="utf-8").replace("{{SCHEMA}}", schema_name)
    with connection.cursor() as cursor:
        cursor.execute(sql)
    connection.commit()


def _truncate_tables(connection, schema_name: str) -> None:
    with connection.cursor() as cursor:
        for table_name in reversed(TABLE_LOAD_ORDER):
            _execute(cursor, f'TRUNCATE TABLE "{schema_name}"."{table_name}" CASCADE;')
    connection.commit()


def _insert_frame(connection, schema_name: str, table_name: str, frame: pd.DataFrame) -> None:
    columns = list(frame.columns)
    column_list = ", ".join(f'"{column}"' for column in columns)
    placeholders = ", ".join(["%s"] * len(columns))
    statement = f'INSERT INTO "{schema_name}"."{table_name}" ({column_list}) VALUES ({placeholders})'
    rows = [tuple(row) for row in frame.itertuples(index=False, name=None)]

    with connection.cursor() as cursor:
        _execute_many(cursor, statement, rows)
    connection.commit()


def _replace_frame(connection, schema_name: str, table_name: str, frame: pd.DataFrame) -> None:
    with connection.cursor() as cursor:
        _execute(cursor, f'TRUNCATE TABLE "{schema_name}"."{table_name}";')
    connection.commit()
    if not frame.empty:
        _insert_frame(connection, schema_name, table_name, frame)


def _frame_to_tuples(frame: pd.DataFrame) -> list:
    return [tuple(row) for row in frame.itertuples(index=False, name=None)]


def load_star_schema(settings: Settings, customers_dim: pd.DataFrame, products_dim: pd.DataFrame, date_dim: pd.DataFrame, fact_sales: pd.DataFrame) -> None:
    connection = connect(settings)
    try:
        initialize_schema(connection, settings.schema_path, settings.db_schema)
        _truncate_tables(connection, settings.db_schema)
        _insert_frame(connection, settings.db_schema, "customers_dim", customers_dim)
        _insert_frame(connection, settings.db_schema, "products_dim", products_dim)
        _insert_frame(connection, settings.db_schema, "date_dim", date_dim)
        _insert_frame(connection, settings.db_schema, "fact_sales", fact_sales)
    finally:
        connection.close()


def load_forecasts(settings: Settings, forecast: ForecastResult) -> None:
    connection = connect(settings)
    try:
        initialize_schema(connection, settings.schema_path, settings.db_schema)
        _replace_frame(connection, settings.db_schema, "revenue_forecast", forecast.revenue_forecast)
        _replace_frame(connection, settings.db_schema, "order_forecast", forecast.order_forecast)
        _replace_frame(connection, settings.db_schema, "category_forecast", forecast.category_forecast)
        _replace_frame(connection, settings.db_schema, "product_forecast", forecast.product_forecast)
    finally:
        connection.close()


def stage_stream_events(settings: Settings, events_frame: pd.DataFrame) -> int:
    if events_frame.empty:
        return 0

    connection = connect(settings)
    try:
        initialize_schema(connection, settings.schema_path, settings.db_schema)
        rows = _frame_to_tuples(events_frame)
        statement = f'''
            INSERT INTO "{settings.db_schema}"."staging_sales_events" (
                event_id,
                order_id,
                customer_id,
                customer_name,
                customer_city,
                customer_signup_date,
                product_id,
                product_name,
                category,
                unit_price,
                quantity,
                order_date,
                event_time,
                source
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
        '''
        with connection.cursor() as cursor:
            _execute_many(cursor, statement, rows)
        connection.commit()
        return len(rows)
    finally:
        connection.close()


def consolidate_stream_events(settings: Settings) -> dict:
    connection = connect(settings)
    try:
        initialize_schema(connection, settings.schema_path, settings.db_schema)
        query = f'''
            SELECT
                event_id,
                order_id,
                customer_id,
                customer_name,
                customer_city,
                customer_signup_date,
                product_id,
                product_name,
                category,
                unit_price,
                quantity,
                order_date,
                event_time,
                source
            FROM "{settings.db_schema}"."staging_sales_events"
            WHERE processed_at IS NULL
            ORDER BY event_time, event_id
        '''
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
        events = pd.DataFrame(rows, columns=columns)

        if events.empty:
            return {"staged_events": 0, "customers_upserted": 0, "products_upserted": 0, "fact_rows_upserted": 0}

        events["order_id"] = pd.to_numeric(events["order_id"], errors="coerce")
        events["customer_id"] = pd.to_numeric(events["customer_id"], errors="coerce")
        events["product_id"] = pd.to_numeric(events["product_id"], errors="coerce")
        events["quantity"] = pd.to_numeric(events["quantity"], errors="coerce")
        events["unit_price"] = pd.to_numeric(events["unit_price"], errors="coerce")
        events["customer_signup_date"] = pd.to_datetime(events["customer_signup_date"], errors="coerce").dt.date
        events["order_date"] = pd.to_datetime(events["order_date"], errors="coerce").dt.date
        events["event_time"] = pd.to_datetime(events["event_time"], errors="coerce")
        events = events.dropna(
            subset=[
                "order_id",
                "customer_id",
                "product_id",
                "quantity",
                "unit_price",
                "customer_signup_date",
                "order_date",
                "event_time",
            ]
        )
        events["order_id"] = events["order_id"].astype(int)
        events["customer_id"] = events["customer_id"].astype(int)
        events["product_id"] = events["product_id"].astype(int)
        events["quantity"] = events["quantity"].astype(int)

        customers_dim = (
            events[["customer_id", "customer_name", "customer_city", "customer_signup_date"]]
            .drop_duplicates(subset=["customer_id"])
            .rename(
                columns={
                    "customer_name": "name",
                    "customer_city": "city",
                    "customer_signup_date": "signup_date",
                }
            )
        )

        products_dim = (
            events[["product_id", "product_name", "category", "unit_price"]]
            .drop_duplicates(subset=["product_id"])
            .rename(columns={"unit_price": "price"})
        )

        date_dim = pd.DataFrame({"date": sorted(pd.to_datetime(events["order_date"]).dt.date.unique())})
        date_dim["date"] = pd.to_datetime(date_dim["date"])
        date_dim["day"] = date_dim["date"].dt.day
        date_dim["month"] = date_dim["date"].dt.month
        date_dim["month_name"] = date_dim["date"].dt.month_name()
        date_dim["quarter"] = date_dim["date"].dt.quarter
        date_dim["year"] = date_dim["date"].dt.year
        date_dim["date"] = date_dim["date"].dt.date

        fact_sales = events.copy()
        fact_sales["revenue"] = (fact_sales["quantity"] * fact_sales["unit_price"]).round(2)
        fact_sales["date"] = pd.to_datetime(fact_sales["order_date"]).dt.date
        fact_sales = (
            fact_sales.groupby(["order_id", "customer_id", "product_id", "date"], as_index=False)
            .agg(quantity=("quantity", "sum"), revenue=("revenue", "sum"))
        )

        with connection.cursor() as cursor:
            customer_statement = f'''
                INSERT INTO "{settings.db_schema}"."customers_dim" AS target (
                    customer_id, name, city, signup_date
                ) VALUES (%s, %s, %s, %s)
                ON CONFLICT (customer_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    city = EXCLUDED.city,
                    signup_date = LEAST(target.signup_date, EXCLUDED.signup_date)
            '''
            _execute_many(cursor, customer_statement, _frame_to_tuples(customers_dim))

            product_statement = f'''
                INSERT INTO "{settings.db_schema}"."products_dim" (
                    product_id, product_name, category, price
                ) VALUES (%s, %s, %s, %s)
                ON CONFLICT (product_id) DO UPDATE SET
                    product_name = EXCLUDED.product_name,
                    category = EXCLUDED.category,
                    price = EXCLUDED.price
            '''
            _execute_many(cursor, product_statement, _frame_to_tuples(products_dim))

            date_statement = f'''
                INSERT INTO "{settings.db_schema}"."date_dim" (
                    date, day, month, month_name, quarter, year
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (date) DO NOTHING
            '''
            _execute_many(cursor, date_statement, _frame_to_tuples(date_dim))

            fact_statement = f'''
                INSERT INTO "{settings.db_schema}"."fact_sales" AS target (
                    order_id, customer_id, product_id, date, quantity, revenue
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (order_id, product_id) DO UPDATE SET
                    quantity = target.quantity + EXCLUDED.quantity,
                    revenue = target.revenue + EXCLUDED.revenue
            '''
            _execute_many(cursor, fact_statement, _frame_to_tuples(fact_sales))

            processed_statement = f'''
                UPDATE "{settings.db_schema}"."staging_sales_events"
                SET processed_at = CURRENT_TIMESTAMP
                WHERE event_id = ANY(%s)
            '''
            cursor.execute(processed_statement, (events["event_id"].tolist(),))
        connection.commit()

        return {
            "staged_events": int(len(events)),
            "customers_upserted": int(len(customers_dim)),
            "products_upserted": int(len(products_dim)),
            "fact_rows_upserted": int(len(fact_sales)),
        }
    finally:
        connection.close()


def replay_staged_stream_events(settings: Settings) -> dict:
    connection = connect(settings)
    try:
        initialize_schema(connection, settings.schema_path, settings.db_schema)
        with connection.cursor() as cursor:
            _execute(
                cursor,
                f'UPDATE "{settings.db_schema}"."staging_sales_events" SET processed_at = NULL WHERE processed_at IS NOT NULL;'
            )
        connection.commit()
    finally:
        connection.close()

    return consolidate_stream_events(settings)
