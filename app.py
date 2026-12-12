from __future__ import annotations

import io
import json
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.adapters import UploadValidationError, read_uploaded_files
from ecommerce_dw.config import Settings
from ecommerce_dw.dashboard import build_dashboard_frames
from ecommerce_dw.pipeline import run_pipeline_from_frames


st.set_page_config(
    page_title="Ecommerce Data Warehouse",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PALETTE = {
    "bg": "#0b1020",
    "panel": "#121a2b",
    "panel_alt": "#0f1727",
    "panel_soft": "#1a2338",
    "border": "rgba(148, 163, 184, 0.16)",
    "text": "#eef2ff",
    "muted": "#93a0ba",
    "cyan": "#2dd4bf",
    "blue": "#60a5fa",
    "purple": "#8b5cf6",
    "pink": "#ec4899",
    "amber": "#f59e0b",
    "green": "#22c55e",
}

st.markdown(
    f"""
    <style>
    :root {{
        --bg: {PALETTE["bg"]};
        --panel: {PALETTE["panel"]};
        --panel-alt: {PALETTE["panel_alt"]};
        --panel-soft: {PALETTE["panel_soft"]};
        --border: {PALETTE["border"]};
        --text: {PALETTE["text"]};
        --muted: {PALETTE["muted"]};
        --cyan: {PALETTE["cyan"]};
        --blue: {PALETTE["blue"]};
        --purple: {PALETTE["purple"]};
        --pink: {PALETTE["pink"]};
        --amber: {PALETTE["amber"]};
        --green: {PALETTE["green"]};
    }}
    .stApp {{
        background:
            radial-gradient(circle at top left, rgba(45, 212, 191, 0.10), transparent 22%),
            radial-gradient(circle at top right, rgba(139, 92, 246, 0.14), transparent 26%),
            linear-gradient(180deg, #0a0f1c 0%, #0b1020 100%);
        color: var(--text);
    }}
    .stApp [data-testid="stAppViewContainer"] > .main,
    .stApp [data-testid="block-container"] {{
        background: transparent;
    }}
    .stApp [data-testid="block-container"] {{
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        max-width: 1440px;
    }}
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp li, .stApp span, .stApp label {{
        color: var(--text) !important;
    }}
    .stApp [data-baseweb="select"] > div,
    .stApp [data-testid="stFileUploaderDropzone"] {{
        background: rgba(15, 23, 39, 0.92) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
    }}
    .stApp button[kind="primary"],
    .stApp [data-testid="baseButton-primary"] {{
        background: linear-gradient(135deg, var(--blue) 0%, var(--purple) 100%) !important;
        color: #f8fafc !important;
        border: none !important;
        border-radius: 8px !important;
        box-shadow: 0 12px 28px rgba(96, 165, 250, 0.18);
    }}
    .stApp button[kind="secondary"] {{
        border-radius: 8px !important;
        border: 1px solid var(--border) !important;
        background: rgba(15, 23, 39, 0.86) !important;
        color: var(--text) !important;
    }}
    .stApp [data-testid="stMetric"] {{
        background: linear-gradient(180deg, rgba(18, 26, 43, 0.98) 0%, rgba(15, 23, 39, 0.98) 100%);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.95rem 1rem;
        box-shadow: 0 16px 32px rgba(2, 6, 23, 0.28);
    }}
    .stApp [data-testid="stMetricLabel"] {{
        color: var(--muted) !important;
        text-transform: uppercase;
        font-size: 0.72rem;
        letter-spacing: 0.04em;
    }}
    .stApp [data-testid="stMetricValue"] {{
        color: var(--text) !important;
        font-size: 1.55rem !important;
    }}
    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.45rem;
    }}
    .stTabs [data-baseweb="tab"] {{
        background: rgba(15, 23, 39, 0.8) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        padding: 0.35rem 0.8rem !important;
    }}
    .stDataFrame, .stAlert, .stExpander, .stMarkdown pre {{
        border-radius: 8px !important;
        border: 1px solid var(--border) !important;
        background: rgba(15, 23, 39, 0.88) !important;
    }}
    .hero-shell {{
        padding: 1.25rem 0 0.8rem;
        border: none;
        border-radius: 0;
        background: transparent;
        box-shadow: none;
        margin-bottom: 0.6rem;
    }}
    .hero-kicker {{
        color: var(--cyan);
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 0.35rem;
    }}
    .hero-title {{
        font-size: 4rem;
        font-weight: 800;
        line-height: 1.04;
        margin: 0;
        letter-spacing: 0;
        background: linear-gradient(90deg, var(--cyan) 0%, var(--blue) 48%, #a78bfa 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}
    .hero-subtitle {{
        color: var(--muted);
        font-size: 1.15rem;
        margin: 0.65rem 0 0;
    }}
    .dashboard-title {{
        font-size: 3.4rem;
        font-weight: 800;
        margin: 0 0 0.3rem;
        line-height: 1;
        color: var(--text) !important;
    }}
    .dashboard-subtitle {{
        color: var(--muted);
        margin: 0 0 1rem;
        font-size: 1rem;
    }}
    .center-controls {{
        max-width: 900px;
        margin: 0 auto;
    }}
    .landing-controls {{
        max-width: 540px;
        margin: 1rem auto 0;
    }}
    .landing-upload {{
        display: flex;
        justify-content: center;
        margin: 1.1rem auto 0.8rem;
    }}
    .top-actions {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.75rem;
        margin: 0.4rem 0 1.4rem;
    }}
    .section-card {{
        padding: 0.95rem 1rem 0.55rem;
        border: 1px solid var(--border);
        border-radius: 8px;
        background: linear-gradient(180deg, rgba(18, 26, 43, 0.96) 0%, rgba(15, 23, 39, 0.96) 100%);
        box-shadow: 0 14px 28px rgba(2, 6, 23, 0.24);
        margin-bottom: 1rem;
    }}
    .section-title {{
        font-size: 1rem;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }}
    .section-copy {{
        color: var(--muted);
        font-size: 0.9rem;
        margin-bottom: 0.7rem;
    }}
    .info-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 0.75rem;
        margin-bottom: 0.85rem;
    }}
    .info-item {{
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.85rem;
        background: rgba(11, 16, 32, 0.55);
    }}
    .info-label {{
        color: var(--muted);
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }}
    .info-value {{
        color: var(--text);
        font-size: 1.05rem;
        font-weight: 700;
        margin-top: 0.2rem;
    }}
    .loader-backdrop {{
        position: fixed;
        inset: 0;
        background: rgba(2, 6, 23, 0.72);
        backdrop-filter: blur(6px);
        z-index: 999999;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    .loader-modal {{
        width: min(420px, calc(100vw - 32px));
        background: linear-gradient(180deg, rgba(18, 26, 43, 0.98) 0%, rgba(11, 16, 32, 0.98) 100%);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 1.15rem 1.1rem;
        box-shadow: 0 28px 60px rgba(2, 6, 23, 0.48);
    }}
    .loader-title {{
        margin: 0 0 0.25rem;
        font-size: 1.05rem;
        font-weight: 700;
    }}
    .loader-copy {{
        margin: 0 0 0.8rem;
        color: var(--muted);
        font-size: 0.92rem;
    }}
    .loader-track {{
        height: 10px;
        border-radius: 999px;
        background: rgba(148, 163, 184, 0.14);
        overflow: hidden;
    }}
    .loader-bar {{
        width: 100%;
        height: 100%;
        transform-origin: left center;
        background: linear-gradient(90deg, var(--cyan) 0%, var(--blue) 45%, var(--purple) 100%);
        animation: loadbar 1.5s ease forwards;
    }}
    @keyframes loadbar {{
        from {{ transform: scaleX(0.02); }}
        to {{ transform: scaleX(1); }}
    }}
    .stApp [data-testid="collapsedControl"] {{
        display: none !important;
    }}
    .stApp [data-testid="stFileUploader"] {{
        width: fit-content;
        margin: 0 auto;
    }}
    .stApp [data-testid="stFileUploaderDropzone"] {{
        min-height: auto !important;
        padding: 0.25rem !important;
        background: transparent !important;
        border: none !important;
    }}
    .stApp [data-testid="stFileUploaderDropzoneInstructions"],
    .stApp [data-testid="stFileUploaderDropzone"] small {{
        display: none !important;
    }}
    .stApp [data-testid="stFileUploaderDropzone"] button {{
        min-width: 170px;
        min-height: 52px;
        border-radius: 999px !important;
        border: 1px solid var(--border) !important;
        background: rgba(15, 23, 39, 0.86) !important;
        color: var(--text) !important;
        font-weight: 700 !important;
        box-shadow: 0 12px 28px rgba(2, 6, 23, 0.24);
    }}
    .stPlotlyChart {{
        margin-bottom: 1.4rem;
    }}
    .section-card, .stMetric {{
        margin-bottom: 1rem;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

settings = Settings.load()


def _save_uploaded_files(uploaded_files: list[object]) -> Path:
    landing_dir = settings.base_dir / "data" / "landing" / "latest"
    landing_dir.mkdir(parents=True, exist_ok=True)
    for existing_file in landing_dir.iterdir():
        if existing_file.is_file():
            existing_file.unlink()
    for uploaded_file in uploaded_files:
        (landing_dir / uploaded_file.name).write_bytes(uploaded_file.getvalue())
    return landing_dir


def _currency(value: float) -> str:
    return f"${value:,.2f}"


def _intfmt(value: float | int) -> str:
    return f"{int(value):,}"


def _pct(value: float) -> str:
    return f"{value:.1f}%"


def _show_loader() -> None:
    overlay = st.empty()
    overlay.markdown(
        """
        <div class="loader-backdrop">
            <div class="loader-modal">
                <div class="loader-title">Analysing your dataset</div>
                <div class="loader-copy">Profiling source files, building warehouse tables, and preparing visual insights.</div>
                <div class="loader-track"><div class="loader-bar"></div></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    time.sleep(1.5)
    overlay.empty()


def _dataset_summary(name: str, df: pd.DataFrame) -> dict[str, object]:
    missing_cells = int(df.isna().sum().sum())
    total_cells = max(int(df.shape[0] * max(df.shape[1], 1)), 1)
    numeric_cols = list(df.select_dtypes(include="number").columns)
    datetime_cols = list(df.select_dtypes(include=["datetime", "datetimetz"]).columns)
    return {
        "dataset": name,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing_cells": missing_cells,
        "missing_pct": round((missing_cells / total_cells) * 100, 2),
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": len(numeric_cols),
        "categorical_columns": int(df.shape[1] - len(numeric_cols) - len(datetime_cols)),
        "memory_mb": round(float(df.memory_usage(deep=True).sum() / (1024 * 1024)), 2),
    }


def _column_profile(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column in df.columns:
        series = df[column]
        non_null = int(series.notna().sum())
        missing = int(series.isna().sum())
        unique = int(series.nunique(dropna=True))
        sample = ""
        min_value = ""
        max_value = ""
        if pd.api.types.is_numeric_dtype(series):
            min_value = round(float(series.min()), 2) if non_null else ""
            max_value = round(float(series.max()), 2) if non_null else ""
        elif pd.api.types.is_datetime64_any_dtype(series):
            min_value = str(series.min()) if non_null else ""
            max_value = str(series.max()) if non_null else ""
        else:
            modes = series.dropna().astype(str).mode()
            sample = modes.iloc[0][:40] if not modes.empty else ""
        rows.append(
            {
                "column": column,
                "dtype": str(series.dtype),
                "non_null_pct": round((non_null / max(len(series), 1)) * 100, 2),
                "missing": missing,
                "unique": unique,
                "sample_or_mode": sample,
                "min": min_value,
                "max": max_value,
            }
        )
    return pd.DataFrame(rows)


def _render_info_cards(summary: dict[str, object]) -> None:
    st.markdown(
        f"""
        <div class="info-grid">
            <div class="info-item"><div class="info-label">Rows</div><div class="info-value">{summary["rows"]:,}</div></div>
            <div class="info-item"><div class="info-label">Columns</div><div class="info-value">{summary["columns"]}</div></div>
            <div class="info-item"><div class="info-label">Missing Cells</div><div class="info-value">{summary["missing_cells"]:,}</div></div>
            <div class="info-item"><div class="info-label">Missing Rate</div><div class="info-value">{summary["missing_pct"]}%</div></div>
            <div class="info-item"><div class="info-label">Duplicate Rows</div><div class="info-value">{summary["duplicate_rows"]:,}</div></div>
            <div class="info-item"><div class="info-label">Memory</div><div class="info-value">{summary["memory_mb"]} MB</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _themed_plot(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=PALETTE["text"],
        margin=dict(l=16, r=16, t=28, b=16),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        xaxis=dict(showgrid=False, zeroline=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(148, 163, 184, 0.10)", zeroline=False),
    )
    return fig


def _build_inventory_plan(result, forecast) -> pd.DataFrame:
    history = (
        result.fact_sales.merge(result.products_dim, on="product_id", how="left")
        .groupby(["product_id", "product_name", "category"], as_index=False)
        .agg(avg_historical_units=("quantity", "mean"))
    )
    inventory = forecast.product_forecast.merge(
        history,
        on="product_name",
        how="left",
    )
    inventory["avg_historical_units"] = inventory["avg_historical_units"].fillna(0).round(2)
    inventory["recommended_stock"] = (inventory["predicted_quantity"] * 1.2).round().astype(int)
    inventory["reorder_level"] = (inventory["predicted_quantity"] * 0.6).round().astype(int)
    inventory["stock_risk"] = inventory.apply(
        lambda row: "High" if row["predicted_quantity"] > max(row["avg_historical_units"] * 40, 1)
        else ("Medium" if row["predicted_quantity"] > max(row["avg_historical_units"] * 20, 1) else "Low"),
        axis=1,
    )
    return inventory[
        [
            "product_name",
            "category",
            "predicted_quantity",
            "recommended_stock",
            "reorder_level",
            "stock_risk",
        ]
    ].sort_values(["stock_risk", "predicted_quantity"], ascending=[True, False])


def _build_customer_segments(result) -> pd.DataFrame:
    fact = result.fact_sales.merge(result.customers_dim, on="customer_id", how="left").copy()
    fact["date"] = pd.to_datetime(fact["date"])
    latest_date = fact["date"].max()
    segments = (
        fact.groupby(["customer_id", "name", "city"], as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            total_revenue=("revenue", "sum"),
            total_units=("quantity", "sum"),
            last_order_date=("date", "max"),
        )
    )
    segments["recency_days"] = (latest_date - segments["last_order_date"]).dt.days
    segments["segment"] = "Occasional"
    segments.loc[
        (segments["total_orders"] >= segments["total_orders"].quantile(0.75))
        & (segments["total_revenue"] >= segments["total_revenue"].quantile(0.75))
        & (segments["recency_days"] <= segments["recency_days"].quantile(0.5)),
        "segment",
    ] = "High Value"
    segments.loc[
        (segments["segment"] == "Occasional")
        & (segments["total_orders"] >= segments["total_orders"].quantile(0.6))
        & (segments["recency_days"] <= segments["recency_days"].quantile(0.65)),
        "segment",
    ] = "Repeat Buyer"
    segments.loc[
        (segments["recency_days"] >= segments["recency_days"].quantile(0.8))
        & (segments["total_orders"] <= segments["total_orders"].quantile(0.35)),
        "segment",
    ] = "At Risk"
    return segments.sort_values(["total_revenue", "total_orders"], ascending=[False, False])


def _build_download_bundle(result, forecast, warehouse_frames: dict[str, pd.DataFrame]) -> bytes:
    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, frame in warehouse_frames.items():
            archive.writestr(f"{name}.csv", frame.to_csv(index=False))
        archive.writestr("insights_report.md", result.insights_report)
        archive.writestr("prediction_report.md", forecast.report)
        archive.writestr("data_quality_report.json", json.dumps(result.data_quality_report, indent=2))
    bundle.seek(0)
    return bundle.getvalue()


def _render_dashboard(state: dict) -> None:
    pipeline_run = state["pipeline_run"]
    result = pipeline_run.result
    forecast = pipeline_run.forecast
    charts = state["charts"]
    warehouse_frames = state["warehouse_frames"]
    raw_frames = state["raw_frames"]

    st.markdown('<div class="dashboard-title">Ecommerce Data Warehouse Dashboard</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="dashboard-subtitle">Built from {pipeline_run.uploaded_dataset.source_name}. Explore history, quality, forecasts, and warehouse outputs.</div>',
        unsafe_allow_html=True,
    )
    action_left, action_right = st.columns([1, 1])
    with action_left:
        if st.button("Back", use_container_width=True):
            st.session_state.pop("dashboard_state", None)
            st.rerun()
    with action_right:
        st.download_button(
            "Download Dashboard Outputs",
            data=_build_download_bundle(result, forecast, warehouse_frames),
            file_name="ecommerce_dashboard_outputs.zip",
            mime="application/zip",
            use_container_width=True,
        )

    source_frames = pipeline_run.uploaded_dataset.canonical_frames
    overview_metrics = charts["overview"].set_index("metric")["value"]
    top_city = charts["revenue_by_city"].iloc[0] if not charts["revenue_by_city"].empty else None
    data_health = {
        "source_name": pipeline_run.uploaded_dataset.source_name,
        "raw_tables": len(raw_frames),
        "warehouse_tables": len(warehouse_frames),
        "top_city": top_city["city"] if top_city is not None else "N/A",
        "top_city_revenue": top_city["total_revenue"] if top_city is not None else 0,
    }

    metric_cols = st.columns(6)
    metric_cols[0].metric("Total Revenue", _currency(float(overview_metrics["Total Revenue"])))
    metric_cols[1].metric("Orders", _intfmt(overview_metrics["Orders"]))
    metric_cols[2].metric("Customers", _intfmt(overview_metrics["Customers"]))
    metric_cols[3].metric("Products", _intfmt(overview_metrics["Products"]))
    metric_cols[4].metric("Avg Order Value", _currency(float(overview_metrics["Avg Order Value"])))
    metric_cols[5].metric("Avg Items / Order", f"{float(overview_metrics['Avg Items Per Order']):.2f}")

    tab_overview, tab_datasets, tab_customers, tab_products, tab_predictions, tab_warehouse = st.tabs(
        ["Overview", "Dataset Health", "Customers", "Products", "Predictions", "Warehouse Tables"]
    )

    with tab_overview:
        st.markdown('<div class="section-card"><div class="section-title">Executive Snapshot</div><div class="section-copy">A denser read on revenue, demand mix, and source readiness.</div></div>', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="info-grid">
                <div class="info-item"><div class="info-label">Dataset Source</div><div class="info-value">{data_health["source_name"]}</div></div>
                <div class="info-item"><div class="info-label">Uploaded Tables</div><div class="info-value">{data_health["raw_tables"]}</div></div>
                <div class="info-item"><div class="info-label">Warehouse Tables</div><div class="info-value">{data_health["warehouse_tables"]}</div></div>
                <div class="info-item"><div class="info-label">Top Revenue City</div><div class="info-value">{data_health["top_city"]}</div></div>
                <div class="info-item"><div class="info-label">Top City Revenue</div><div class="info-value">{_currency(float(data_health["top_city_revenue"]))}</div></div>
                <div class="info-item"><div class="info-label">Clean Fact Rows</div><div class="info-value">{result.data_quality_report["clean_row_counts"]["fact_sales"]:,}</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        left, right = st.columns([1.45, 1])
        with left:
            revenue_fig = px.area(
                charts["monthly_sales"],
                x="month",
                y="monthly_revenue",
                markers=True,
                color_discrete_sequence=[PALETTE["blue"]],
            )
            revenue_fig.update_traces(line=dict(width=3), fillcolor="rgba(96,165,250,0.20)")
            revenue_fig.update_layout(title="Monthly Revenue Trend", yaxis_title="Revenue", xaxis_title="")
            st.plotly_chart(_themed_plot(revenue_fig), use_container_width=True)

        with right:
            category_pie = px.pie(
                charts["revenue_distribution"].head(8),
                names="category",
                values="total_revenue",
                hole=0.56,
                color_discrete_sequence=[
                    PALETTE["cyan"],
                    PALETTE["blue"],
                    PALETTE["purple"],
                    PALETTE["pink"],
                    PALETTE["amber"],
                    PALETTE["green"],
                    "#38bdf8",
                    "#c084fc",
                ],
            )
            category_pie.update_layout(title="Revenue Mix By Category")
            st.plotly_chart(_themed_plot(category_pie), use_container_width=True)

        lower_left, lower_mid, lower_right = st.columns([1.15, 1, 1])
        with lower_left:
            orders_fig = px.bar(
                charts["monthly_orders"],
                x="month",
                y="monthly_orders",
                color_discrete_sequence=[PALETTE["cyan"]],
            )
            orders_fig.update_layout(title="Monthly Order Volume", xaxis_title="", yaxis_title="Orders")
            st.plotly_chart(_themed_plot(orders_fig), use_container_width=True)
        with lower_mid:
            weekday_fig = px.line(
                charts["weekday_sales"],
                x="weekday",
                y="total_revenue",
                markers=True,
                color_discrete_sequence=[PALETTE["purple"]],
            )
            weekday_fig.update_layout(title="Weekday Revenue", xaxis_title="", yaxis_title="Revenue")
            st.plotly_chart(_themed_plot(weekday_fig), use_container_width=True)
        with lower_right:
            bands_fig = px.bar(
                charts["price_bands"],
                x="price_band",
                y="product_count",
                color="price_band",
                color_discrete_sequence=[PALETTE["blue"], PALETTE["cyan"], PALETTE["purple"], PALETTE["amber"]],
            )
            bands_fig.update_layout(title="Product Price Bands", xaxis_title="", yaxis_title="Products", showlegend=False)
            st.plotly_chart(_themed_plot(bands_fig), use_container_width=True)

        quality_cols = st.columns(3)
        raw_counts = result.data_quality_report["raw_row_counts"]
        clean_counts = result.data_quality_report["clean_row_counts"]
        quality_cols[0].metric("Raw Rows", _intfmt(sum(raw_counts.values())))
        quality_cols[1].metric("Clean Rows", _intfmt(sum(clean_counts.values())))
        raw_missing = sum(sum(v.values()) for v in result.data_quality_report["raw_missing_values"].values())
        quality_cols[2].metric("Raw Missing Cells", _intfmt(raw_missing))

        quality_table = pd.DataFrame(
            [
                {"table": table, "raw_rows": raw_counts.get(table, 0), "missing_cells": sum(missing.values())}
                for table, missing in result.data_quality_report["raw_missing_values"].items()
            ]
        )
        st.dataframe(quality_table, use_container_width=True, hide_index=True)

    with tab_datasets:
        st.markdown('<div class="section-card"><div class="section-title">Dataset Summary</div><div class="section-copy">Inspect every uploaded source and transformed table with dataset-level info and column statistics.</div></div>', unsafe_allow_html=True)

        dataset_scope = st.radio(
            "Dataset scope",
            options=["Uploaded source tables", "Warehouse tables"],
            horizontal=True,
        )
        active_frames = source_frames if dataset_scope == "Uploaded source tables" else warehouse_frames

        summary_frame = pd.DataFrame([_dataset_summary(name, frame) for name, frame in active_frames.items()])
        st.dataframe(summary_frame, use_container_width=True, hide_index=True)

        selected_dataset = st.selectbox("Inspect dataset", options=list(active_frames.keys()))
        selected_frame = active_frames[selected_dataset]
        _render_info_cards(_dataset_summary(selected_dataset, selected_frame))

        st.markdown("#### Column Statistics")
        st.dataframe(_column_profile(selected_frame), use_container_width=True, hide_index=True)

        st.markdown("#### Preview")
        st.dataframe(selected_frame.head(200), use_container_width=True)

    with tab_customers:
        left, right = st.columns([1.1, 1])
        with left:
            customer_fig = px.bar(
                charts["active_customers"],
                x="name",
                y="total_orders",
                color="total_revenue",
                color_continuous_scale=["#0f172a", PALETTE["cyan"], PALETTE["blue"]],
            )
            customer_fig.update_layout(title="Most Active Customers", xaxis_title="", yaxis_title="Orders", coloraxis_showscale=False)
            st.plotly_chart(_themed_plot(customer_fig), use_container_width=True)
        with right:
            city_fig = px.bar(
                charts["revenue_by_city"],
                x="city",
                y="total_revenue",
                color_discrete_sequence=[PALETTE["purple"]],
            )
            city_fig.update_layout(title="Top Revenue Cities", xaxis_title="", yaxis_title="Revenue")
            st.plotly_chart(_themed_plot(city_fig), use_container_width=True)
        st.dataframe(charts["active_customers"], use_container_width=True, hide_index=True)

    with tab_products:
        left, right = st.columns([1.2, 1])
        with left:
            product_fig = px.bar(
                charts["top_products"],
                x="product_name",
                y="total_units",
                color="total_revenue",
                color_continuous_scale=["#132238", PALETTE["blue"], PALETTE["cyan"]],
            )
            product_fig.update_layout(title="Top Selling Products", xaxis_title="", yaxis_title="Units", coloraxis_showscale=False)
            st.plotly_chart(_themed_plot(product_fig), use_container_width=True)
        with right:
            category_fig = px.bar(
                charts["category_sales"].head(10),
                x="category",
                y="total_revenue",
                color="total_units",
                color_continuous_scale=["#1f2937", PALETTE["purple"], PALETTE["pink"]],
            )
            category_fig.update_layout(title="Category Revenue And Volume", xaxis_title="", yaxis_title="Revenue", coloraxis_showscale=False)
            st.plotly_chart(_themed_plot(category_fig), use_container_width=True)
        st.dataframe(charts["top_products"], use_container_width=True, hide_index=True)

    with tab_predictions:
        forecast_cols = st.columns(4)
        forecast_cols[0].metric("Next 30-Day Revenue", _currency(float(forecast.summary["predicted_revenue"])))
        forecast_cols[1].metric("Next 30-Day Orders", _intfmt(forecast.summary["predicted_orders"]))
        forecast_cols[2].metric("Best Category", forecast.summary["best_category"])
        forecast_cols[3].metric("Best Product", forecast.summary["best_product"])

        st.markdown("### What-If Simulator")
        sim_left, sim_right = st.columns([1, 1.35])
        with sim_left:
            order_growth = st.slider("Order growth assumption", min_value=-20, max_value=50, value=10, step=5)
            avg_order_change = st.slider("Average order value change", min_value=-15, max_value=25, value=5, step=5)
            base_revenue = float(forecast.summary["predicted_revenue"])
            base_orders = int(forecast.summary["predicted_orders"])
            simulated_orders = int(round(base_orders * (1 + order_growth / 100)))
            simulated_revenue = round(base_revenue * (1 + order_growth / 100) * (1 + avg_order_change / 100), 2)
            scenario_name = "Growth scenario" if simulated_revenue >= base_revenue else "Pressure scenario"
            st.metric("Scenario", scenario_name)
            st.metric("Projected Orders", _intfmt(simulated_orders))
            st.metric("Projected Revenue", _currency(simulated_revenue))
        with sim_right:
            scenario_frame = pd.DataFrame(
                {
                    "scenario": ["Base forecast", "What-if scenario"],
                    "orders": [base_orders, simulated_orders],
                    "revenue": [base_revenue, simulated_revenue],
                }
            )
            scenario_fig = px.bar(
                scenario_frame,
                x="scenario",
                y="revenue",
                color="scenario",
                color_discrete_sequence=[PALETTE["blue"], PALETTE["cyan"]],
            )
            scenario_fig.update_layout(title="Revenue Impact Of Scenario Change", xaxis_title="", yaxis_title="Revenue", showlegend=False)
            st.plotly_chart(_themed_plot(scenario_fig), use_container_width=True)

        daily_history = result.fact_sales.copy()
        daily_history["date"] = pd.to_datetime(daily_history["date"])
        daily_history = (
            daily_history.groupby("date", as_index=False)["revenue"]
            .sum()
            .sort_values("date")
            .tail(120)
            .rename(columns={"date": "day", "revenue": "historical_revenue"})
        )
        revenue_forecast_chart = forecast.revenue_forecast.rename(
            columns={"forecast_date": "day", "predicted_revenue": "forecast_revenue"}
        )[["day", "forecast_revenue"]]
        revenue_forecast_chart["day"] = pd.to_datetime(revenue_forecast_chart["day"])

        combo_fig = go.Figure()
        combo_fig.add_trace(
            go.Scatter(
                x=daily_history["day"],
                y=daily_history["historical_revenue"],
                mode="lines",
                name="Historical revenue",
                line=dict(color=PALETTE["blue"], width=3),
            )
        )
        combo_fig.add_trace(
            go.Scatter(
                x=revenue_forecast_chart["day"],
                y=revenue_forecast_chart["forecast_revenue"],
                mode="lines+markers",
                name="Forecast revenue",
                line=dict(color=PALETTE["cyan"], width=3, dash="dot"),
            )
        )
        combo_fig.update_layout(title="Historical vs Forecast Revenue", xaxis_title="", yaxis_title="Revenue")

        order_fig = px.line(
            forecast.order_forecast,
            x="forecast_date",
            y="predicted_orders",
            markers=True,
            color_discrete_sequence=[PALETTE["purple"]],
        )
        order_fig.update_layout(title="Forecast Orders", xaxis_title="", yaxis_title="Orders")

        pred_left, pred_right = st.columns([1.25, 1])
        pred_left.plotly_chart(_themed_plot(combo_fig), use_container_width=True)
        pred_right.plotly_chart(_themed_plot(order_fig), use_container_width=True)

        category_forecast_fig = px.pie(
            forecast.category_forecast.head(8),
            names="category",
            values="predicted_revenue",
            hole=0.5,
            color_discrete_sequence=[
                PALETTE["cyan"],
                PALETTE["purple"],
                PALETTE["blue"],
                PALETTE["pink"],
                PALETTE["amber"],
                PALETTE["green"],
            ],
        )
        category_forecast_fig.update_layout(title="Predicted Category Revenue Mix")

        product_forecast_fig = px.bar(
            forecast.product_forecast.head(12),
            x="product_name",
            y="predicted_quantity",
            color_discrete_sequence=[PALETTE["amber"]],
        )
        product_forecast_fig.update_layout(title="Predicted Product Demand", xaxis_title="", yaxis_title="Quantity")

        pred_mix, pred_products = st.columns([1, 1.25])
        pred_mix.plotly_chart(_themed_plot(category_forecast_fig), use_container_width=True)
        pred_products.plotly_chart(_themed_plot(product_forecast_fig), use_container_width=True)

        st.markdown("### Inventory Planning")
        inventory_plan = _build_inventory_plan(result, forecast)
        inv_left, inv_right = st.columns([1.1, 1])
        with inv_left:
            inventory_fig = px.bar(
                inventory_plan.head(12),
                x="product_name",
                y="recommended_stock",
                color="stock_risk",
                color_discrete_map={"Low": PALETTE["green"], "Medium": PALETTE["amber"], "High": PALETTE["pink"]},
            )
            inventory_fig.update_layout(title="Recommended Stock By Product", xaxis_title="", yaxis_title="Units")
            st.plotly_chart(_themed_plot(inventory_fig), use_container_width=True)
        with inv_right:
            risk_counts = (
                inventory_plan.groupby("stock_risk", as_index=False)
                .agg(products=("product_name", "count"))
                .sort_values("products", ascending=False)
            )
            risk_fig = px.pie(
                risk_counts,
                names="stock_risk",
                values="products",
                hole=0.5,
                color="stock_risk",
                color_discrete_map={"Low": PALETTE["green"], "Medium": PALETTE["amber"], "High": PALETTE["pink"]},
            )
            risk_fig.update_layout(title="Inventory Risk Mix")
            st.plotly_chart(_themed_plot(risk_fig), use_container_width=True)
        st.dataframe(inventory_plan.head(20), use_container_width=True, hide_index=True)

        st.markdown("### Customer Segmentation")
        customer_segments = _build_customer_segments(result)
        seg_left, seg_right = st.columns([1, 1.2])
        with seg_left:
            segment_counts = (
                customer_segments.groupby("segment", as_index=False)
                .agg(customers=("customer_id", "count"))
                .sort_values("customers", ascending=False)
            )
            segment_fig = px.bar(
                segment_counts,
                x="segment",
                y="customers",
                color="segment",
                color_discrete_map={
                    "High Value": PALETTE["cyan"],
                    "Repeat Buyer": PALETTE["blue"],
                    "Occasional": PALETTE["purple"],
                    "At Risk": PALETTE["pink"],
                },
            )
            segment_fig.update_layout(title="Customer Segment Mix", xaxis_title="", yaxis_title="Customers", showlegend=False)
            st.plotly_chart(_themed_plot(segment_fig), use_container_width=True)
        with seg_right:
            top_segment_customers = customer_segments.head(12)
            segment_revenue_fig = px.bar(
                top_segment_customers,
                x="name",
                y="total_revenue",
                color="segment",
                color_discrete_map={
                    "High Value": PALETTE["cyan"],
                    "Repeat Buyer": PALETTE["blue"],
                    "Occasional": PALETTE["purple"],
                    "At Risk": PALETTE["pink"],
                },
            )
            segment_revenue_fig.update_layout(title="Top Customers By Segment", xaxis_title="", yaxis_title="Revenue")
            st.plotly_chart(_themed_plot(segment_revenue_fig), use_container_width=True)
        st.dataframe(
            customer_segments[["name", "city", "segment", "total_orders", "total_revenue", "recency_days"]].head(20),
            use_container_width=True,
            hide_index=True,
        )

        st.dataframe(forecast.category_forecast, use_container_width=True, hide_index=True)
        st.dataframe(forecast.product_forecast, use_container_width=True, hide_index=True)

    with tab_warehouse:
        warehouse_table = st.selectbox("Inspect transformed warehouse table", options=list(warehouse_frames.keys()))
        frame = warehouse_frames[warehouse_table]
        _render_info_cards(_dataset_summary(warehouse_table, frame))
        st.dataframe(frame.head(500), use_container_width=True)

        csv_buffer = io.StringIO()
        frame.to_csv(csv_buffer, index=False)
        st.download_button(
            label=f"Download {warehouse_table}.csv",
            data=csv_buffer.getvalue(),
            file_name=f"{warehouse_table}.csv",
            mime="text/csv",
        )

    if pipeline_run.uploaded_dataset.notes:
        with st.expander("Summary", expanded=False):
            for note in pipeline_run.uploaded_dataset.notes:
                st.write(f"- {note}")


def _render_landing() -> None:
    st.markdown(
        """
        <section class="hero-shell center-controls">
            <div class="hero-kicker">Realtime Warehouse Insights</div>
            <h1 class="hero-title">Ecommerce Data Warehouse</h1>
            <p class="hero-subtitle">Upload your raw files, transform them into an analytics warehouse, and open the dashboard on a separate page.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="landing-upload">', unsafe_allow_html=True)
    uploaded_files = st.file_uploader(
        "Upload",
        type=["csv", "json"],
        accept_multiple_files=True,
        label_visibility="collapsed",
    )
    st.markdown('</div>', unsafe_allow_html=True)

    controls_left, controls_mid, controls_right = st.columns([1, 2, 1])
    with controls_mid:
        dataset_type = st.selectbox(
            "Dataset format",
            options=["online_retail", "olist"],
            format_func=lambda value: {
                "online_retail": "Single Dataset",
                "olist": "Multiple Dataset",
            }[value],
        )
        run_clicked = st.button("Transform And Build Dashboard", type="primary", use_container_width=True)

    if run_clicked:
        if not uploaded_files:
            st.error("Upload files first.")
            return
        try:
            _show_loader()
            raw_frames = read_uploaded_files(uploaded_files)
            _save_uploaded_files(uploaded_files)
            pipeline_run = run_pipeline_from_frames(
                dataset_type=dataset_type,
                raw_frames=raw_frames,
                processed_dir=settings.processed_dir,
                output_dir=settings.output_dir,
            )
            result = pipeline_run.result
            forecast = pipeline_run.forecast
            charts = build_dashboard_frames(result)
            warehouse_frames = {
                "customers_dim": result.customers_dim,
                "products_dim": result.products_dim,
                "date_dim": result.date_dim,
                "fact_sales": result.fact_sales,
                "revenue_forecast": forecast.revenue_forecast,
                "order_forecast": forecast.order_forecast,
                "category_forecast": forecast.category_forecast,
                "product_forecast": forecast.product_forecast,
            }
            st.session_state["dashboard_state"] = {
                "pipeline_run": pipeline_run,
                "charts": charts,
                "warehouse_frames": warehouse_frames,
                "raw_frames": raw_frames,
            }
            st.rerun()
        except UploadValidationError as exc:
            st.error(str(exc))
        except Exception as exc:  # pragma: no cover
            st.exception(exc)

if "dashboard_state" in st.session_state:
    _render_dashboard(st.session_state["dashboard_state"])
else:
    _render_landing()
