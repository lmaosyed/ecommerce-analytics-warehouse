from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


REQUIRED_COLUMNS = {
    "customers": ["customer_id", "name", "email", "city", "signup_date"],
    "products": ["product_id", "product_name", "category", "price"],
    "orders": ["order_id", "customer_id", "order_date"],
    "order_items": ["order_item_id", "order_id", "product_id", "quantity", "price"],
}


@dataclass
class ETLResult:
    customers_clean: pd.DataFrame
    products_clean: pd.DataFrame
    orders_clean: pd.DataFrame
    order_items_clean: pd.DataFrame
    customers_dim: pd.DataFrame
    products_dim: pd.DataFrame
    date_dim: pd.DataFrame
    fact_sales: pd.DataFrame
    data_quality_report: dict[str, Any]
    insights_report: str


def _read_dataset(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() == ".json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported file format: {path}")


def _validate_columns(df: pd.DataFrame, dataset_name: str) -> None:
    required = REQUIRED_COLUMNS[dataset_name]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"{dataset_name} is missing required columns: {missing}")


def _missing_summary(df: pd.DataFrame) -> dict[str, int]:
    return {column: int(count) for column, count in df.isna().sum().items() if int(count) > 0}


def extract(raw_dir: Path) -> dict[str, pd.DataFrame]:
    files = {
        "customers": raw_dir / "customers.json",
        "products": raw_dir / "products.csv",
        "orders": raw_dir / "orders.csv",
        "order_items": raw_dir / "order_items.json",
    }

    datasets: dict[str, pd.DataFrame] = {}
    for name, path in files.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing raw dataset: {path}")
        datasets[name] = _read_dataset(path)
        _validate_columns(datasets[name], name)
    return datasets


def _clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    customers = df.copy()
    customers = customers.drop_duplicates(subset=["customer_id"], keep="first")
    customers["customer_id"] = pd.to_numeric(customers["customer_id"], errors="coerce")
    customers["signup_date"] = pd.to_datetime(customers["signup_date"], errors="coerce").dt.date
    customers["email"] = customers["email"].astype(str).str.strip().str.lower()
    customers["city"] = customers["city"].fillna("Unknown").replace("", "Unknown")
    customers["name"] = customers["name"].astype(str).str.strip()

    customers = customers.dropna(subset=["customer_id", "name", "email", "signup_date"])
    customers["customer_id"] = customers["customer_id"].astype(int)
    return customers.sort_values("customer_id").reset_index(drop=True)


def _clean_products(df: pd.DataFrame) -> pd.DataFrame:
    products = df.copy()
    products = products.drop_duplicates(subset=["product_id"], keep="first")
    products["product_id"] = pd.to_numeric(products["product_id"], errors="coerce")
    products["price"] = pd.to_numeric(products["price"], errors="coerce")
    products["category"] = products["category"].fillna("Uncategorized").replace("", "Uncategorized")
    products["product_name"] = products["product_name"].astype(str).str.strip()

    category_medians = products.groupby("category")["price"].transform("median")
    overall_median = products["price"].median()
    products["price"] = products["price"].fillna(category_medians).fillna(overall_median)

    products = products.dropna(subset=["product_id", "product_name", "price"])
    products["product_id"] = products["product_id"].astype(int)
    products["price"] = products["price"].round(2)
    return products.sort_values("product_id").reset_index(drop=True)


def _clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    orders = df.copy()
    orders = orders.drop_duplicates(subset=["order_id"], keep="first")
    orders["order_id"] = pd.to_numeric(orders["order_id"], errors="coerce")
    orders["customer_id"] = pd.to_numeric(orders["customer_id"], errors="coerce")
    orders["order_date"] = pd.to_datetime(orders["order_date"], errors="coerce").dt.date

    orders = orders.dropna(subset=["order_id", "customer_id", "order_date"])
    orders["order_id"] = orders["order_id"].astype(int)
    orders["customer_id"] = orders["customer_id"].astype(int)
    return orders.sort_values("order_id").reset_index(drop=True)


def _clean_order_items(df: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    order_items = df.copy()
    order_items = order_items.drop_duplicates(subset=["order_item_id"], keep="first")
    order_items["order_item_id"] = pd.to_numeric(order_items["order_item_id"], errors="coerce")
    order_items["order_id"] = pd.to_numeric(order_items["order_id"], errors="coerce")
    order_items["product_id"] = pd.to_numeric(order_items["product_id"], errors="coerce")
    order_items["quantity"] = pd.to_numeric(order_items["quantity"], errors="coerce")
    order_items["price"] = pd.to_numeric(order_items["price"], errors="coerce")

    product_price_lookup = products.set_index("product_id")["price"]
    order_items["quantity"] = order_items["quantity"].fillna(1)
    order_items.loc[order_items["quantity"] <= 0, "quantity"] = 1
    order_items["price"] = order_items["price"].fillna(order_items["product_id"].map(product_price_lookup))

    order_items = order_items.dropna(subset=["order_item_id", "order_id", "product_id", "price"])
    order_items["order_item_id"] = order_items["order_item_id"].astype(int)
    order_items["order_id"] = order_items["order_id"].astype(int)
    order_items["product_id"] = order_items["product_id"].astype(int)
    order_items["quantity"] = order_items["quantity"].astype(int)
    order_items["price"] = order_items["price"].round(2)
    return order_items.sort_values("order_item_id").reset_index(drop=True)


def _build_fact_sales(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    customers_dim: pd.DataFrame,
    products_dim: pd.DataFrame,
) -> pd.DataFrame:
    fact = order_items.merge(orders, on="order_id", how="inner")
    fact = fact[fact["customer_id"].isin(customers_dim["customer_id"])]
    fact = fact[fact["product_id"].isin(products_dim["product_id"])]
    fact["revenue"] = (fact["quantity"] * fact["price"]).round(2)
    fact["date"] = pd.to_datetime(fact["order_date"]).dt.date

    fact = (
        fact.groupby(["order_id", "customer_id", "product_id", "date"], as_index=False)
        .agg(quantity=("quantity", "sum"), revenue=("revenue", "sum"))
        .sort_values(["date", "order_id", "product_id"])
        .reset_index(drop=True)
    )
    fact["revenue"] = fact["revenue"].round(2)
    return fact


def _build_date_dim(fact_sales: pd.DataFrame) -> pd.DataFrame:
    date_dim = pd.DataFrame({"date": sorted(fact_sales["date"].unique())})
    date_dim["date"] = pd.to_datetime(date_dim["date"])
    date_dim["day"] = date_dim["date"].dt.day
    date_dim["month"] = date_dim["date"].dt.month
    date_dim["month_name"] = date_dim["date"].dt.month_name()
    date_dim["quarter"] = date_dim["date"].dt.quarter
    date_dim["year"] = date_dim["date"].dt.year
    date_dim["date"] = date_dim["date"].dt.date
    return date_dim


def _build_insights(
    fact_sales: pd.DataFrame,
    products_dim: pd.DataFrame,
    customers_dim: pd.DataFrame,
) -> str:
    total_revenue = fact_sales["revenue"].sum()

    top_products = (
        fact_sales.merge(products_dim, on="product_id", how="left")
        .groupby("product_name", as_index=False)["quantity"]
        .sum()
        .sort_values("quantity", ascending=False)
        .head(5)
    )

    monthly_sales = fact_sales.copy()
    monthly_sales["month"] = pd.to_datetime(monthly_sales["date"]).dt.to_period("M").astype(str)
    monthly_sales = (
        monthly_sales.groupby("month", as_index=False)["revenue"]
        .sum()
        .sort_values("month")
    )

    active_customers = (
        fact_sales.merge(customers_dim, on="customer_id", how="left")
        .groupby(["customer_id", "name"], as_index=False)
        .agg(total_orders=("order_id", "nunique"), total_revenue=("revenue", "sum"))
        .sort_values(["total_orders", "total_revenue"], ascending=[False, False])
        .head(5)
    )

    category_sales = (
        fact_sales.merge(products_dim, on="product_id", how="left")
        .groupby("category", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
    )

    lines = [
        "# Sample Insights",
        "",
        f"- Total revenue: ${total_revenue:,.2f}",
        f"- Total orders loaded: {fact_sales['order_id'].nunique()}",
        f"- Total customers loaded: {customers_dim['customer_id'].nunique()}",
        f"- Total products loaded: {products_dim['product_id'].nunique()}",
        "",
        "## Top Selling Products",
        "",
    ]

    for row in top_products.itertuples(index=False):
        lines.append(f"- {row.product_name}: {int(row.quantity)} units")

    lines.extend(["", "## Monthly Revenue Trend", ""])
    for row in monthly_sales.itertuples(index=False):
        lines.append(f"- {row.month}: ${row.revenue:,.2f}")

    lines.extend(["", "## Most Active Customers", ""])
    for row in active_customers.itertuples(index=False):
        lines.append(
            f"- {row.name} (customer_id={row.customer_id}): {int(row.total_orders)} orders, ${row.total_revenue:,.2f} revenue"
        )

    lines.extend(["", "## Category-wise Sales", ""])
    for row in category_sales.itertuples(index=False):
        lines.append(f"- {row.category}: ${row.revenue:,.2f}")

    return "\n".join(lines) + "\n"


def transform(datasets: dict[str, pd.DataFrame]) -> ETLResult:
    data_quality_report = {
        "raw_row_counts": {name: int(len(df)) for name, df in datasets.items()},
        "raw_missing_values": {name: _missing_summary(df) for name, df in datasets.items()},
    }

    customers_clean = _clean_customers(datasets["customers"])
    products_clean = _clean_products(datasets["products"])
    orders_clean = _clean_orders(datasets["orders"])
    order_items_clean = _clean_order_items(datasets["order_items"], products_clean)

    orders_clean = orders_clean[orders_clean["customer_id"].isin(customers_clean["customer_id"])]
    order_items_clean = order_items_clean[order_items_clean["order_id"].isin(orders_clean["order_id"])]
    order_items_clean = order_items_clean[order_items_clean["product_id"].isin(products_clean["product_id"])]

    customers_dim = customers_clean[["customer_id", "name", "city", "signup_date"]].copy()
    products_dim = products_clean[["product_id", "product_name", "category", "price"]].copy()
    fact_sales = _build_fact_sales(orders_clean, order_items_clean, customers_dim, products_dim)
    date_dim = _build_date_dim(fact_sales)
    insights_report = _build_insights(fact_sales, products_dim, customers_dim)

    data_quality_report["clean_row_counts"] = {
        "customers_clean": int(len(customers_clean)),
        "products_clean": int(len(products_clean)),
        "orders_clean": int(len(orders_clean)),
        "order_items_clean": int(len(order_items_clean)),
        "customers_dim": int(len(customers_dim)),
        "products_dim": int(len(products_dim)),
        "date_dim": int(len(date_dim)),
        "fact_sales": int(len(fact_sales)),
    }

    return ETLResult(
        customers_clean=customers_clean,
        products_clean=products_clean,
        orders_clean=orders_clean,
        order_items_clean=order_items_clean,
        customers_dim=customers_dim,
        products_dim=products_dim,
        date_dim=date_dim,
        fact_sales=fact_sales,
        data_quality_report=data_quality_report,
        insights_report=insights_report,
    )


def write_outputs(result: ETLResult, processed_dir: Path, output_dir: Path) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames = {
        "customers_clean.csv": result.customers_clean,
        "products_clean.csv": result.products_clean,
        "orders_clean.csv": result.orders_clean,
        "order_items_clean.csv": result.order_items_clean,
        "customers_dim.csv": result.customers_dim,
        "products_dim.csv": result.products_dim,
        "date_dim.csv": result.date_dim,
        "fact_sales.csv": result.fact_sales,
    }

    for filename, frame in frames.items():
        frame.to_csv(processed_dir / filename, index=False)

    (output_dir / "sample_insights.md").write_text(result.insights_report, encoding="utf-8")
    quality_lines = ["# Data Quality Report", ""]
    quality_lines.append("## Raw Row Counts")
    for key, value in result.data_quality_report["raw_row_counts"].items():
        quality_lines.append(f"- {key}: {value}")
    quality_lines.append("")
    quality_lines.append("## Raw Missing Values")
    for key, value in result.data_quality_report["raw_missing_values"].items():
        quality_lines.append(f"- {key}: {value or '{}'}")
    quality_lines.append("")
    quality_lines.append("## Clean Row Counts")
    for key, value in result.data_quality_report["clean_row_counts"].items():
        quality_lines.append(f"- {key}: {value}")
    (output_dir / "data_quality_report.md").write_text("\n".join(quality_lines) + "\n", encoding="utf-8")
