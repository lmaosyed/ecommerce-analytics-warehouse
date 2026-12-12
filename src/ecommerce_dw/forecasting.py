from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ecommerce_dw.etl import ETLResult


MODEL_NAME = "trend_moving_average_v1"
FORECAST_DAYS = 30


@dataclass
class ForecastResult:
    revenue_forecast: pd.DataFrame
    order_forecast: pd.DataFrame
    category_forecast: pd.DataFrame
    product_forecast: pd.DataFrame
    summary: dict
    report: str


def _daily_history(fact_sales: pd.DataFrame) -> pd.DataFrame:
    daily = fact_sales.copy()
    daily["date"] = pd.to_datetime(daily["date"])
    daily = (
        daily.groupby("date", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("order_id", "nunique"), quantity=("quantity", "sum"))
        .sort_values("date")
    )

    if daily.empty:
        return daily

    full_range = pd.date_range(daily["date"].min(), daily["date"].max(), freq="D")
    daily = daily.set_index("date").reindex(full_range, fill_value=0).rename_axis("date").reset_index()
    return daily


def _trend_forecast(series: pd.Series, periods: int = FORECAST_DAYS) -> list[float]:
    values = pd.to_numeric(series, errors="coerce").fillna(0).astype(float).tolist()
    if not values:
        return [0.0] * periods

    recent_window = min(14, len(values))
    baseline = sum(values[-recent_window:]) / recent_window

    if len(values) >= 14:
        previous_window = values[-(recent_window * 2):-recent_window]
        if previous_window:
            previous_avg = sum(previous_window) / len(previous_window)
            daily_trend = (baseline - previous_avg) / recent_window
        else:
            daily_trend = 0.0
    elif len(values) >= 2:
        daily_trend = (values[-1] - values[0]) / max(len(values) - 1, 1)
    else:
        daily_trend = 0.0

    weekday_profile = pd.Series(values).groupby(pd.Series(range(len(values))) % 7).mean().to_dict()
    overall_avg = sum(values) / len(values) if values else 0.0

    predictions = []
    for step in range(1, periods + 1):
        trend_value = baseline + (daily_trend * step)
        weekday_index = (len(values) + step - 1) % 7
        weekday_factor = 1.0
        if overall_avg > 0:
            weekday_factor = weekday_profile.get(weekday_index, overall_avg) / overall_avg
        prediction = max(trend_value * weekday_factor, 0.0)
        if baseline > 0:
            prediction = max(prediction, baseline * 0.25)
        predictions.append(prediction)
    return predictions


def _forecast_dates(daily: pd.DataFrame, periods: int = FORECAST_DAYS) -> pd.DatetimeIndex:
    if daily.empty:
        start_date = pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
    else:
        start_date = pd.to_datetime(daily["date"].max()) + pd.Timedelta(days=1)
    return pd.date_range(start_date, periods=periods, freq="D")


def _recent_share(frame: pd.DataFrame, group_column: str, value_column: str) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=[group_column, "recent_revenue", "recent_quantity", "share"])

    history = frame.copy()
    history["date"] = pd.to_datetime(history["date"])
    cutoff = history["date"].max() - pd.Timedelta(days=90)
    recent = history[history["date"] >= cutoff]
    if recent.empty:
        recent = history

    grouped = (
        recent.groupby(group_column, as_index=False)
        .agg(recent_revenue=("revenue", "sum"), recent_quantity=("quantity", "sum"))
        .sort_values(value_column, ascending=False)
    )
    total = grouped[value_column].sum()
    grouped["share"] = grouped[value_column] / total if total else 0
    return grouped


def build_forecasts(result: ETLResult, periods: int = FORECAST_DAYS) -> ForecastResult:
    fact_sales = result.fact_sales.copy()
    products_dim = result.products_dim.copy()

    daily = _daily_history(fact_sales)
    forecast_dates = _forecast_dates(daily, periods)

    revenue_values = _trend_forecast(daily["revenue"] if not daily.empty else pd.Series(dtype=float), periods)
    order_values = _trend_forecast(daily["orders"] if not daily.empty else pd.Series(dtype=float), periods)
    quantity_values = _trend_forecast(daily["quantity"] if not daily.empty else pd.Series(dtype=float), periods)

    created_at = pd.Timestamp.utcnow().replace(tzinfo=None)
    revenue_forecast = pd.DataFrame(
        {
            "forecast_date": forecast_dates.date,
            "predicted_revenue": [round(value, 2) for value in revenue_values],
            "model_name": MODEL_NAME,
            "created_at": created_at,
        }
    )
    order_forecast = pd.DataFrame(
        {
            "forecast_date": forecast_dates.date,
            "predicted_orders": [max(round(value), 0) for value in order_values],
            "model_name": MODEL_NAME,
            "created_at": created_at,
        }
    )

    future_revenue_total = float(revenue_forecast["predicted_revenue"].sum())
    future_quantity_total = max(float(sum(quantity_values)), 1.0)
    fact_with_products = fact_sales.merge(products_dim, on="product_id", how="left")

    category_share = _recent_share(fact_with_products, "category", "recent_revenue")
    category_forecast = category_share.head(10).copy()
    category_forecast["forecast_period_start"] = forecast_dates.min().date()
    category_forecast["forecast_period_end"] = forecast_dates.max().date()
    category_forecast["predicted_revenue"] = (category_forecast["share"] * future_revenue_total).round(2)
    category_forecast["predicted_quantity"] = (
        category_forecast["recent_quantity"] / max(category_forecast["recent_quantity"].sum(), 1) * future_quantity_total
    ).round().astype(int)
    category_forecast["model_name"] = MODEL_NAME
    category_forecast["created_at"] = created_at
    category_forecast = category_forecast[
        [
            "forecast_period_start",
            "forecast_period_end",
            "category",
            "predicted_revenue",
            "predicted_quantity",
            "model_name",
            "created_at",
        ]
    ]

    product_share = _recent_share(fact_with_products, "product_name", "recent_quantity")
    product_forecast = product_share.head(10).copy()
    product_forecast["forecast_period_start"] = forecast_dates.min().date()
    product_forecast["forecast_period_end"] = forecast_dates.max().date()
    product_forecast["predicted_quantity"] = (
        product_forecast["share"] * future_quantity_total
    ).round().astype(int)
    product_forecast["predicted_revenue"] = (product_forecast["share"] * future_revenue_total).round(2)
    product_forecast["model_name"] = MODEL_NAME
    product_forecast["created_at"] = created_at
    product_forecast = product_forecast[
        [
            "forecast_period_start",
            "forecast_period_end",
            "product_name",
            "predicted_quantity",
            "predicted_revenue",
            "model_name",
            "created_at",
        ]
    ]

    best_category = category_forecast.iloc[0]["category"] if not category_forecast.empty else "N/A"
    best_product = product_forecast.iloc[0]["product_name"] if not product_forecast.empty else "N/A"
    summary = {
        "forecast_days": periods,
        "predicted_revenue": round(future_revenue_total, 2),
        "predicted_orders": int(order_forecast["predicted_orders"].sum()),
        "best_category": best_category,
        "best_product": best_product,
        "model_name": MODEL_NAME,
    }

    report = _build_forecast_report(summary, revenue_forecast, order_forecast, category_forecast, product_forecast)
    return ForecastResult(
        revenue_forecast=revenue_forecast,
        order_forecast=order_forecast,
        category_forecast=category_forecast,
        product_forecast=product_forecast,
        summary=summary,
        report=report,
    )


def _build_forecast_report(
    summary: dict,
    revenue_forecast: pd.DataFrame,
    order_forecast: pd.DataFrame,
    category_forecast: pd.DataFrame,
    product_forecast: pd.DataFrame,
) -> str:
    lines = [
        "# Prediction Report",
        "",
        f"- Model: {summary['model_name']}",
        f"- Forecast horizon: {summary['forecast_days']} days",
        f"- Predicted revenue: ${summary['predicted_revenue']:,.2f}",
        f"- Predicted orders: {summary['predicted_orders']:,}",
        f"- Best predicted category: {summary['best_category']}",
        f"- Best predicted product: {summary['best_product']}",
        "",
        "## Top Predicted Categories",
        "",
    ]
    for row in category_forecast.head(5).itertuples(index=False):
        lines.append(f"- {row.category}: ${row.predicted_revenue:,.2f}, {int(row.predicted_quantity):,} units")

    lines.extend(["", "## Top Predicted Products", ""])
    for row in product_forecast.head(5).itertuples(index=False):
        lines.append(f"- {row.product_name}: {int(row.predicted_quantity):,} units, ${row.predicted_revenue:,.2f}")

    lines.extend(["", "## Forecast Method", ""])
    lines.append(
        "The forecast uses recent moving averages, trend changes, and weekly seasonality from historical warehouse sales."
    )
    lines.append("Category and product demand are estimated from their recent contribution to revenue and quantity.")
    return "\n".join(lines) + "\n"


def write_forecast_outputs(forecast: ForecastResult, processed_dir: Path, output_dir: Path) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    forecast.revenue_forecast.to_csv(processed_dir / "revenue_forecast.csv", index=False)
    forecast.order_forecast.to_csv(processed_dir / "order_forecast.csv", index=False)
    forecast.category_forecast.to_csv(processed_dir / "category_forecast.csv", index=False)
    forecast.product_forecast.to_csv(processed_dir / "product_forecast.csv", index=False)
    (output_dir / "prediction_report.md").write_text(forecast.report, encoding="utf-8")
