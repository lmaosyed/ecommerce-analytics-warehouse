from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from ecommerce_dw.adapters import UploadedDataset, normalize_uploaded_dataset
from ecommerce_dw.config import Settings
from ecommerce_dw.etl import ETLResult, transform, write_outputs
from ecommerce_dw.forecasting import ForecastResult, build_forecasts, write_forecast_outputs


@dataclass
class PipelineRun:
    uploaded_dataset: UploadedDataset
    result: ETLResult
    forecast: ForecastResult
    processed_dir: Optional[Path]
    output_dir: Optional[Path]


def _read_frame(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        try:
            return pd.read_csv(path)
        except UnicodeDecodeError:
            return pd.read_csv(path, encoding="latin1")
    if path.suffix.lower() == ".json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported file type: {path}")


def read_frames_from_directory(input_dir: Path) -> Dict[str, pd.DataFrame]:
    input_dir = Path(input_dir)
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    frames = {}
    for path in sorted(input_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in {".csv", ".json"}:
            frames[path.name] = _read_frame(path)

    if not frames:
        raise FileNotFoundError(f"No CSV or JSON files found in {input_dir}")
    return frames


def run_pipeline_from_frames(
    dataset_type: str,
    raw_frames: Dict[str, pd.DataFrame],
    processed_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    load_to_postgres: bool = False,
    settings: Optional[Settings] = None,
) -> PipelineRun:
    uploaded_dataset = normalize_uploaded_dataset(dataset_type, raw_frames)
    result = transform(uploaded_dataset.canonical_frames)
    forecast = build_forecasts(result)

    if processed_dir is not None and output_dir is not None:
        write_outputs(result, processed_dir, output_dir)
        write_forecast_outputs(forecast, processed_dir, output_dir)

    if load_to_postgres:
        settings = settings or Settings.load()
        from ecommerce_dw.postgres import load_forecasts, load_star_schema, replay_staged_stream_events

        load_star_schema(
            settings=settings,
            customers_dim=result.customers_dim,
            products_dim=result.products_dim,
            date_dim=result.date_dim,
            fact_sales=result.fact_sales,
        )
        replay_staged_stream_events(settings)
        load_forecasts(settings, forecast)

    return PipelineRun(
        uploaded_dataset=uploaded_dataset,
        result=result,
        forecast=forecast,
        processed_dir=processed_dir,
        output_dir=output_dir,
    )


def run_pipeline_from_directory(
    dataset_type: str,
    input_dir: Path,
    processed_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    load_to_postgres: bool = False,
    settings: Optional[Settings] = None,
) -> PipelineRun:
    raw_frames = read_frames_from_directory(input_dir)
    return run_pipeline_from_frames(
        dataset_type=dataset_type,
        raw_frames=raw_frames,
        processed_dir=processed_dir,
        output_dir=output_dir,
        load_to_postgres=load_to_postgres,
        settings=settings,
    )
