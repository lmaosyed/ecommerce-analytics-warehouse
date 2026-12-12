from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.pipeline import run_pipeline_from_directory


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the warehouse pipeline on an uploaded raw-data folder.")
    parser.add_argument("--dataset-type", choices=["online_retail", "olist", "canonical"], required=True)
    parser.add_argument("--input-dir", required=True, help="Folder containing uploaded raw files.")
    parser.add_argument("--processed-dir", help="Folder for cleaned and warehouse-ready CSV outputs.")
    parser.add_argument("--output-dir", help="Folder for markdown insight reports.")
    parser.add_argument("--load-postgres", action="store_true", help="Load the resulting star schema into PostgreSQL.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings.load()

    processed_dir = Path(args.processed_dir) if args.processed_dir else settings.processed_dir
    output_dir = Path(args.output_dir) if args.output_dir else settings.output_dir

    pipeline_run = run_pipeline_from_directory(
        dataset_type=args.dataset_type,
        input_dir=Path(args.input_dir),
        processed_dir=processed_dir,
        output_dir=output_dir,
        load_to_postgres=args.load_postgres,
        settings=settings,
    )

    print(f"Dataset source: {pipeline_run.uploaded_dataset.source_name}")
    print(f"Orders loaded: {pipeline_run.result.fact_sales['order_id'].nunique()}")
    print(f"Revenue loaded: ${pipeline_run.result.fact_sales['revenue'].sum():,.2f}")
    print(f"Processed outputs: {processed_dir}")
    print(f"Insight outputs: {output_dir}")


if __name__ == "__main__":
    main()
