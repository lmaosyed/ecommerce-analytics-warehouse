from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import random
import time
import uuid

import pandas as pd

from ecommerce_dw.config import Settings
from ecommerce_dw.postgres import stage_stream_events

try:
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import NoBrokersAvailable, TopicAlreadyExistsError
except ImportError:  # pragma: no cover
    KafkaConsumer = None
    KafkaProducer = None
    KafkaAdminClient = None
    NewTopic = None
    NoBrokersAvailable = Exception
    TopicAlreadyExistsError = Exception


STREAM_COLUMNS = [
    "event_id",
    "order_id",
    "customer_id",
    "customer_name",
    "customer_city",
    "customer_signup_date",
    "product_id",
    "product_name",
    "category",
    "unit_price",
    "quantity",
    "order_date",
    "event_time",
    "source",
]


def _require_kafka() -> None:
    if KafkaProducer is None or KafkaConsumer is None or KafkaAdminClient is None:
        raise RuntimeError("Kafka dependencies are not installed. Install requirements with kafka-python.")


def ensure_topic(settings: Settings, retries: int = 10, delay_seconds: float = 3.0) -> None:
    _require_kafka()
    last_error = None
    for _ in range(retries):
        try:
            admin = KafkaAdminClient(bootstrap_servers=settings.kafka_bootstrap_servers, client_id="warehouse-admin")
            try:
                topic = NewTopic(name=settings.kafka_topic, num_partitions=1, replication_factor=1)
                admin.create_topics([topic], validate_only=False)
            except TopicAlreadyExistsError:
                pass
            finally:
                admin.close()
            return
        except NoBrokersAvailable as exc:
            last_error = exc
            time.sleep(delay_seconds)
    raise RuntimeError(f"Kafka broker was not reachable at {settings.kafka_bootstrap_servers}.") from last_error


def build_sample_stream_events(processed_dir: Path, count: int, seed: int = 42) -> list:
    processed_dir = Path(processed_dir)
    customers = pd.read_csv(processed_dir / "customers_dim.csv")
    products = pd.read_csv(processed_dir / "products_dim.csv")

    fact_path = processed_dir / "fact_sales.csv"
    if fact_path.exists():
        fact_sales = pd.read_csv(fact_path)
        next_order_id = int(fact_sales["order_id"].max()) + 1
    else:
        next_order_id = 1

    rng = random.Random(seed)
    today = datetime.now(timezone.utc)
    events = []

    for index in range(count):
        customer = customers.iloc[rng.randrange(len(customers))]
        product = products.iloc[rng.randrange(len(products))]
        quantity = rng.randint(1, 4)
        unit_price = round(float(product["price"]) * rng.choice([0.95, 1.0, 1.05]), 2)
        event_timestamp = today.isoformat()
        events.append(
            {
                "event_id": uuid.uuid4().hex,
                "order_id": int(next_order_id + index),
                "customer_id": int(customer["customer_id"]),
                "customer_name": str(customer["name"]),
                "customer_city": str(customer["city"]),
                "customer_signup_date": str(customer["signup_date"]),
                "product_id": int(product["product_id"]),
                "product_name": str(product["product_name"]),
                "category": str(product["category"]),
                "unit_price": unit_price,
                "quantity": quantity,
                "order_date": today.date().isoformat(),
                "event_time": event_timestamp,
                "source": "kafka-simulator",
            }
        )
    return events


def produce_events(settings: Settings, events: list, delay_ms: int = 0) -> int:
    _require_kafka()
    ensure_topic(settings)
    producer = KafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        value_serializer=lambda value: json.dumps(value).encode("utf-8"),
        key_serializer=lambda value: value.encode("utf-8"),
    )
    try:
        for event in events:
            producer.send(settings.kafka_topic, key=event["event_id"], value=event)
            if delay_ms > 0:
                time.sleep(delay_ms / 1000)
        producer.flush()
    finally:
        producer.close()
    return len(events)


def normalize_stream_frame(events: list) -> pd.DataFrame:
    frame = pd.DataFrame(events)
    missing_columns = [column for column in STREAM_COLUMNS if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Stream event payload is missing required fields: {missing_columns}")

    frame = frame[STREAM_COLUMNS].copy()
    frame["order_id"] = pd.to_numeric(frame["order_id"], errors="coerce")
    frame["customer_id"] = pd.to_numeric(frame["customer_id"], errors="coerce")
    frame["product_id"] = pd.to_numeric(frame["product_id"], errors="coerce")
    frame["unit_price"] = pd.to_numeric(frame["unit_price"], errors="coerce").round(2)
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="coerce")
    frame["customer_signup_date"] = pd.to_datetime(frame["customer_signup_date"], errors="coerce").dt.date
    frame["order_date"] = pd.to_datetime(frame["order_date"], errors="coerce").dt.date
    frame["event_time"] = pd.to_datetime(frame["event_time"], errors="coerce")

    frame = frame.dropna(
        subset=[
            "event_id",
            "order_id",
            "customer_id",
            "customer_name",
            "customer_city",
            "customer_signup_date",
            "product_id",
            "product_name",
            "category",
            "unit_price",
            "quantity",
            "order_date",
            "event_time",
        ]
    )
    frame["order_id"] = frame["order_id"].astype(int)
    frame["customer_id"] = frame["customer_id"].astype(int)
    frame["product_id"] = frame["product_id"].astype(int)
    frame["quantity"] = frame["quantity"].astype(int)
    return frame


def consume_forever(settings: Settings, poll_timeout_ms: int = 1000, max_records: int = 250) -> None:
    _require_kafka()
    ensure_topic(settings)
    consumer = KafkaConsumer(
        settings.kafka_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_consumer_group,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=lambda value: json.loads(value.decode("utf-8")),
        key_deserializer=lambda value: value.decode("utf-8") if value else None,
    )
    print(
        f"Kafka consumer connected to {settings.kafka_bootstrap_servers}, topic={settings.kafka_topic}, group={settings.kafka_consumer_group}",
        flush=True,
    )
    try:
        while True:
            polled = consumer.poll(timeout_ms=poll_timeout_ms, max_records=max_records)
            events = []
            for _, messages in polled.items():
                for message in messages:
                    payload = message.value
                    if payload is not None:
                        events.append(payload)
            if not events:
                continue

            frame = normalize_stream_frame(events)
            inserted = stage_stream_events(settings, frame)
            consumer.commit()
            print(f"Staged {inserted} streaming events into PostgreSQL.", flush=True)
    except KeyboardInterrupt:  # pragma: no cover
        print("Stopping Kafka consumer.", flush=True)
    finally:
        consumer.close()
