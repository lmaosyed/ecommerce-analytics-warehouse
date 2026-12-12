from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    raw_dir: Path
    processed_dir: Path
    output_dir: Path
    schema_path: Path
    query_path: Path
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_schema: str
    kafka_bootstrap_servers: str
    kafka_topic: str
    kafka_consumer_group: str

    @classmethod
    def load(cls) -> "Settings":
        base_dir = Path(__file__).resolve().parents[2]
        return cls(
            base_dir=base_dir,
            raw_dir=base_dir / "data" / "raw",
            processed_dir=base_dir / "data" / "processed",
            output_dir=base_dir / "outputs",
            schema_path=base_dir / "sql" / "schema.sql",
            query_path=base_dir / "sql" / "analytical_queries.sql",
            db_host=os.getenv("PGHOST", "localhost"),
            db_port=int(os.getenv("PGPORT", "5432")),
            db_name=os.getenv("PGDATABASE", "ecommerce_dw"),
            db_user=os.getenv("PGUSER", "postgres"),
            db_password=os.getenv("PGPASSWORD", "postgres"),
            db_schema=os.getenv("PGSCHEMA", "analytics_dw"),
            kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
            kafka_topic=os.getenv("KAFKA_TOPIC", "ecommerce-transactions"),
            kafka_consumer_group=os.getenv("KAFKA_CONSUMER_GROUP", "warehouse-stream-consumer"),
        )
