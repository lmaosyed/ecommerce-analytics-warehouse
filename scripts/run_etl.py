from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.etl import extract, transform, write_outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the e-commerce warehouse ETL pipeline.")
    parser.add_argument("--skip-load", action="store_true", help="Transform data and write cleaned outputs without loading PostgreSQL.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings.load()

    datasets = extract(settings.raw_dir)
    result = transform(datasets)
    write_outputs(result, settings.processed_dir, settings.output_dir)

    print("ETL transformation complete.")
    print(f"Processed outputs written to {settings.processed_dir}")
    print(f"Insights report written to {settings.output_dir / 'sample_insights.md'}")
    print(f"Fact rows: {len(result.fact_sales)}")
    sys.stdout.flush()

    if args.skip_load:
        print("Skipping PostgreSQL load as requested.")
        return

    try:
        from ecommerce_dw.postgres import load_star_schema

        load_star_schema(
            settings=settings,
            customers_dim=result.customers_dim,
            products_dim=result.products_dim,
            date_dim=result.date_dim,
            fact_sales=result.fact_sales,
        )
    except Exception as exc:
        raise SystemExit(f"Warehouse load failed: {exc}") from exc
    print(f"Warehouse tables loaded into schema '{settings.db_schema}' on database '{settings.db_name}'.")


if __name__ == "__main__":
    main()
