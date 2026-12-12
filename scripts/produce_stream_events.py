from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.streaming import build_sample_stream_events, produce_events


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulate live e-commerce transactions by publishing events to Kafka.")
    parser.add_argument("--count", type=int, default=25, help="Number of events to publish.")
    parser.add_argument("--delay-ms", type=int, default=0, help="Delay between events in milliseconds.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible event generation.")
    parser.add_argument(
        "--processed-dir",
        default=str(ROOT / "data" / "processed"),
        help="Directory containing customers_dim.csv and products_dim.csv.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings.load()
    events = build_sample_stream_events(Path(args.processed_dir), count=args.count, seed=args.seed)
    produced = produce_events(settings, events, delay_ms=args.delay_ms)
    print(f"Published {produced} events to Kafka topic '{settings.kafka_topic}'.")


if __name__ == "__main__":
    main()
