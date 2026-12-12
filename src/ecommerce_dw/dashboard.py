from __future__ import annotations

from typing import Dict

import pandas as pd

from ecommerce_dw.etl import ETLResult


def build_dashboard_frames(result: ETLResult) -> Dict[str, pd.DataFrame]:
    fact_sales = result.fact_sales.copy()
    products_dim = result.products_dim.copy()
    customers_dim = result.customers_dim.copy()
    fact_sales["date"] = pd.to_datetime(fact_sales["date"])

    overview = pd.DataFrame(
        [
            {
                "metric": "Total Revenue",
                "value": round(float(fact_sales["revenue"].sum()), 2),
            },
            {
                "metric": "Orders",
                "value": int(fact_sales["order_id"].nunique()),
            },
            {
                "metric": "Customers",
                "value": int(customers_dim["customer_id"].nunique()),
            },
            {
                "metric": "Products",
                "value": int(products_dim["product_id"].nunique()),
            },
            {
                "metric": "Avg Order Value",
                "value": round(float(fact_sales["revenue"].sum() / max(fact_sales["order_id"].nunique(), 1)), 2),
            },
            {
                "metric": "Avg Items Per Order",
                "value": round(float(fact_sales["quantity"].sum() / max(fact_sales["order_id"].nunique(), 1)), 2),
            },
        ]
    )

    top_products = (
        fact_sales.merge(products_dim, on="product_id", how="left")
        .groupby(["product_id", "product_name"], as_index=False)
        .agg(total_units=("quantity", "sum"), total_revenue=("revenue", "sum"))
        .sort_values(["total_units", "total_revenue"], ascending=[False, False])
        .head(10)
    )

    monthly_sales = fact_sales.copy()
    monthly_sales["month"] = monthly_sales["date"].dt.to_period("M").astype(str)
    monthly_sales = (
        monthly_sales.groupby("month", as_index=False)["revenue"]
        .sum()
        .sort_values("month")
        .rename(columns={"revenue": "monthly_revenue"})
    )
    monthly_orders = fact_sales.copy()
    monthly_orders["month"] = monthly_orders["date"].dt.to_period("M").astype(str)
    monthly_orders = (
        monthly_orders.groupby("month", as_index=False)
        .agg(monthly_orders=("order_id", "nunique"))
        .sort_values("month")
    )

    active_customers = (
        fact_sales.merge(customers_dim, on="customer_id", how="left")
        .groupby(["customer_id", "name"], as_index=False)
        .agg(total_orders=("order_id", "nunique"), total_revenue=("revenue", "sum"))
        .sort_values(["total_orders", "total_revenue"], ascending=[False, False])
        .head(10)
    )

    category_sales = (
        fact_sales.merge(products_dim, on="product_id", how="left")
        .groupby("category", as_index=False)
        .agg(total_units=("quantity", "sum"), total_revenue=("revenue", "sum"))
        .sort_values("total_revenue", ascending=False)
    )
    revenue_by_city = (
        fact_sales.merge(customers_dim, on="customer_id", how="left")
        .groupby("city", as_index=False)
        .agg(total_revenue=("revenue", "sum"), total_orders=("order_id", "nunique"))
        .sort_values("total_revenue", ascending=False)
        .head(10)
    )
    weekday_sales = fact_sales.copy()
    weekday_sales["weekday"] = weekday_sales["date"].dt.day_name()
    weekday_sales["weekday_number"] = weekday_sales["date"].dt.dayofweek
    weekday_sales = (
        weekday_sales.groupby(["weekday_number", "weekday"], as_index=False)
        .agg(total_revenue=("revenue", "sum"), total_orders=("order_id", "nunique"))
        .sort_values("weekday_number")
        .drop(columns=["weekday_number"])
    )
    price_bands = products_dim.copy()
    price_bands["price_band"] = pd.cut(
        price_bands["price"],
        bins=[0, 25, 75, 150, float("inf")],
        labels=["0-25", "25-75", "75-150", "150+"],
        include_lowest=True,
    )
    price_bands["price_band"] = price_bands["price_band"].astype(str).replace("nan", "Unknown")
    price_bands = (
        price_bands.groupby("price_band", as_index=False)
        .agg(product_count=("product_id", "nunique"))
    )
    revenue_distribution = (
        fact_sales.merge(products_dim, on="product_id", how="left")
        .groupby("category", as_index=False)
        .agg(total_revenue=("revenue", "sum"))
        .sort_values("total_revenue", ascending=False)
    )

    return {
        "overview": overview,
        "top_products": top_products,
        "monthly_sales": monthly_sales,
        "monthly_orders": monthly_orders,
        "active_customers": active_customers,
        "category_sales": category_sales,
        "revenue_by_city": revenue_by_city,
        "weekday_sales": weekday_sales,
        "price_bands": price_bands,
        "revenue_distribution": revenue_distribution,
    }
