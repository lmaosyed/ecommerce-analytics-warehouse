from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Dict, List, Tuple

import pandas as pd


CANONICAL_ALIASES = {
    "customers": ["customers"],
    "products": ["products"],
    "orders": ["orders"],
    "order_items": ["order_items", "order-items", "orderitems"],
}

OLIST_ALIASES = {
    "customers": ["olist_customers_dataset", "customers_dataset"],
    "orders": ["olist_orders_dataset", "orders_dataset"],
    "order_items": ["olist_order_items_dataset", "order_items_dataset"],
    "products": ["olist_products_dataset", "products_dataset"],
    "category_translation": [
        "product_category_name_translation",
        "category_translation",
    ],
}

ONLINE_RETAIL_ALIASES = {
    "transactions": ["data", "online_retail", "online retail", "retail"],
}


@dataclass
class UploadedDataset:
    canonical_frames: Dict[str, pd.DataFrame]
    source_name: str
    notes: List[str]


class UploadValidationError(ValueError):
    pass


def _normalize_name(filename: str) -> str:
    return filename.lower().rsplit(".", 1)[0]


def _read_table(filename: str, payload: bytes) -> pd.DataFrame:
    suffix = filename.lower().rsplit(".", 1)[-1]
    buffer = BytesIO(payload)
    if suffix == "csv":
        try:
            return pd.read_csv(buffer)
        except UnicodeDecodeError:
            buffer.seek(0)
            return pd.read_csv(buffer, encoding="latin1")
    if suffix == "json":
        return pd.read_json(buffer)
    raise UploadValidationError(f"Unsupported file type for '{filename}'. Upload CSV or JSON files.")


def read_uploaded_files(uploaded_files: List[object]) -> Dict[str, pd.DataFrame]:
    frames = {}
    for uploaded_file in uploaded_files:
        frames[uploaded_file.name] = _read_table(uploaded_file.name, uploaded_file.getvalue())
    return frames


def _match_aliases(raw_frames: Dict[str, pd.DataFrame], aliases: Dict[str, List[str]]) -> Dict[str, pd.DataFrame]:
    matched = {}
    normalized_lookup = {_normalize_name(name): frame for name, frame in raw_frames.items()}

    for dataset_name, patterns in aliases.items():
        exact_matches = [frame for normalized_name, frame in normalized_lookup.items() if normalized_name in patterns]
        if exact_matches:
            matched[dataset_name] = exact_matches[0]
            continue
        for normalized_name, frame in normalized_lookup.items():
            if any(pattern in normalized_name for pattern in patterns):
                matched[dataset_name] = frame
                break
    return matched


def normalize_uploaded_dataset(dataset_type: str, raw_frames: Dict[str, pd.DataFrame]) -> UploadedDataset:
    if dataset_type == "canonical":
        matched = _match_aliases(raw_frames, CANONICAL_ALIASES)
        required = ["customers", "products", "orders", "order_items"]
        missing = [name for name in required if name not in matched]
        if missing:
            raise UploadValidationError(
                "Missing canonical files: " + ", ".join(missing) + ". Expected filenames like customers.csv, products.csv, orders.csv, order_items.csv."
            )
        return UploadedDataset(canonical_frames=matched, source_name="Canonical uploads", notes=[])

    if dataset_type == "olist":
        try:
            return _normalize_olist(raw_frames)
        except UploadValidationError:
            return _normalize_orders_details_dataset(raw_frames)

    if dataset_type == "online_retail":
        return _normalize_online_retail(raw_frames)

    raise UploadValidationError(f"Unsupported dataset type: {dataset_type}")


def _require_columns(frame: pd.DataFrame, required: List[str], label: str) -> None:
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise UploadValidationError(f"{label} is missing required columns: {missing}")


def _surrogate_map(values: pd.Series) -> Dict[str, int]:
    unique_values = pd.Series(values.astype(str).dropna().unique()).sort_values().tolist()
    return {value: index + 1 for index, value in enumerate(unique_values)}


def _clean_category(series: pd.Series) -> pd.Series:
    return (
        series.fillna("Uncategorized")
        .astype(str)
        .str.replace("_", " ", regex=False)
        .str.strip()
        .str.title()
    )


def _normalize_olist(raw_frames: Dict[str, pd.DataFrame]) -> UploadedDataset:
    matched = _match_aliases(raw_frames, OLIST_ALIASES)
    required = ["customers", "orders", "order_items", "products"]
    missing = [name for name in required if name not in matched]
    if missing:
        raise UploadValidationError(
            "Missing Olist files: " + ", ".join(missing) + ". Upload customers, orders, order_items, and products CSVs from the Olist dataset."
        )

    customers = matched["customers"].copy()
    orders = matched["orders"].copy()
    order_items = matched["order_items"].copy()
    products = matched["products"].copy()
    category_translation = matched.get("category_translation")

    _require_columns(customers, ["customer_id", "customer_unique_id", "customer_city"], "Olist customers")
    _require_columns(orders, ["order_id", "customer_id", "order_purchase_timestamp"], "Olist orders")
    _require_columns(order_items, ["order_id", "order_item_id", "product_id", "price"], "Olist order_items")
    _require_columns(products, ["product_id", "product_category_name"], "Olist products")

    if "order_status" in orders.columns:
        orders = orders[~orders["order_status"].isin(["canceled", "unavailable"])]

    orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"], errors="coerce")
    order_items["price"] = pd.to_numeric(order_items["price"], errors="coerce")

    customer_lookup = customers[["customer_id", "customer_unique_id", "customer_city"]].drop_duplicates()
    orders_joined = orders.merge(customer_lookup, on="customer_id", how="left")
    orders_joined = orders_joined.dropna(subset=["customer_unique_id", "order_purchase_timestamp"])

    customer_id_map = _surrogate_map(orders_joined["customer_unique_id"])
    order_id_map = _surrogate_map(orders_joined["order_id"])
    product_id_map = _surrogate_map(products["product_id"])

    customer_profiles = (
        orders_joined.sort_values("order_purchase_timestamp")
        .groupby("customer_unique_id", as_index=False)
        .agg(
            city=("customer_city", lambda values: next((value for value in values if isinstance(value, str) and value.strip()), "Unknown")),
            signup_date=("order_purchase_timestamp", "min"),
        )
    )
    customer_profiles["customer_id"] = customer_profiles["customer_unique_id"].map(customer_id_map)
    customer_profiles["name"] = customer_profiles["customer_id"].map(lambda value: f"Customer {value:05d}")
    customer_profiles["email"] = customer_profiles["customer_unique_id"].astype(str).str[:12] + "@olist.local"
    customer_profiles["signup_date"] = customer_profiles["signup_date"].dt.date
    customers_out = customer_profiles[["customer_id", "name", "email", "city", "signup_date"]].copy()

    orders_out = orders_joined[["order_id", "customer_unique_id", "order_purchase_timestamp"]].drop_duplicates().copy()
    orders_out["order_id"] = orders_out["order_id"].map(order_id_map)
    orders_out["customer_id"] = orders_out["customer_unique_id"].map(customer_id_map)
    orders_out["order_date"] = orders_out["order_purchase_timestamp"].dt.date
    orders_out = orders_out[["order_id", "customer_id", "order_date"]]

    grouped_items = (
        order_items.groupby(["order_id", "product_id"], as_index=False)
        .agg(quantity=("order_item_id", "count"), price=("price", "mean"))
        .dropna(subset=["price"])
    )
    grouped_items = grouped_items[grouped_items["order_id"].isin(order_id_map)]
    grouped_items = grouped_items[grouped_items["product_id"].isin(product_id_map)]
    grouped_items["source_product_id"] = grouped_items["product_id"]
    grouped_items["order_item_id"] = range(1, len(grouped_items) + 1)
    grouped_items["order_id"] = grouped_items["order_id"].map(order_id_map)
    grouped_items["product_id"] = grouped_items["product_id"].map(product_id_map)
    order_items_out = grouped_items[["order_item_id", "order_id", "product_id", "quantity", "price"]].copy()

    if category_translation is not None:
        _require_columns(
            category_translation,
            ["product_category_name", "product_category_name_english"],
            "Olist category translation",
        )
        translation_map = category_translation.set_index("product_category_name")["product_category_name_english"]
        products["translated_category"] = products["product_category_name"].map(translation_map)
    else:
        products["translated_category"] = products["product_category_name"]

    product_prices = grouped_items.groupby(["product_id", "source_product_id"], as_index=False)["price"].median()

    products_out = products[["product_id", "translated_category"]].copy()
    products_out["source_product_id"] = products_out["product_id"]
    products_out["product_id"] = products_out["product_id"].map(product_id_map)
    products_out = products_out.merge(product_prices[["product_id", "source_product_id", "price"]], on=["product_id", "source_product_id"], how="left")
    products_out["category"] = _clean_category(products_out["translated_category"])
    products_out["product_name"] = products_out["category"] + " Item " + products_out["source_product_id"].astype(str).str[:8]
    products_out = products_out.dropna(subset=["product_id", "price"])
    products_out = products_out[["product_id", "product_name", "category", "price"]].drop_duplicates(subset=["product_id"])

    notes = [
        "Olist does not ship customer names or emails, so the adapter derives stable placeholder values for dashboard display.",
        "Olist order_items does not include a quantity column; the adapter infers quantity by counting repeated order-product rows.",
        "Product price in the warehouse is estimated from median observed selling price per product.",
    ]

    return UploadedDataset(
        canonical_frames={
            "customers": customers_out,
            "products": products_out,
            "orders": orders_out,
            "order_items": order_items_out,
        },
        source_name="Olist Brazilian E-Commerce Public Dataset",
        notes=notes,
    )


def _infer_retail_category(description: pd.Series) -> pd.Series:
    text = description.fillna("").astype(str).str.upper()
    category = pd.Series(["Miscellaneous"] * len(text), index=text.index)

    rules = [
        ("Christmas", ["CHRISTMAS", "XMAS", "NOEL", "SANTA"]),
        ("Home Decor", ["HEART", "LANTERN", "CUSHION", "PHOTO", "LAMP", "MIRROR", "CLOCK"]),
        ("Kitchen", ["MUG", "PLATE", "BOWL", "JUG", "CUP", "CAKE", "TEA", "KITCHEN"]),
        ("Party", ["PARTY", "BALLOON", "BUNTING", "CELEBRATION"]),
        ("Stationery", ["NOTEBOOK", "PEN", "PENCIL", "PAPER", "CARD", "WRAP", "RIBBON"]),
        ("Accessories", ["BAG", "PURSE", "NECKLACE", "BRACELET", "RING"]),
        ("Storage", ["BOX", "DRAWER", "BASKET", "TIN", "STORAGE"]),
        ("Kids", ["TOY", "DOLL", "CHILD", "BABY"]),
        ("Lighting", ["LIGHT", "LAMP", "CANDLE", "LANTERN"]),
    ]

    for label, keywords in rules:
        pattern = "|".join(keywords)
        category = category.mask(text.str.contains(pattern, regex=True), label)

    return category


def _normalize_online_retail(raw_frames: Dict[str, pd.DataFrame]) -> UploadedDataset:
    matched = _match_aliases(raw_frames, ONLINE_RETAIL_ALIASES)
    if "transactions" not in matched:
        raise UploadValidationError(
            "Missing Online Retail file. Upload the Kaggle/UCI transaction CSV, for example data.csv."
        )

    transactions = matched["transactions"].copy()
    _require_columns(
        transactions,
        [
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
        ],
        "Online Retail transactions",
    )

    transactions["InvoiceDate"] = pd.to_datetime(transactions["InvoiceDate"], errors="coerce")
    transactions["Quantity"] = pd.to_numeric(transactions["Quantity"], errors="coerce")
    transactions["UnitPrice"] = pd.to_numeric(transactions["UnitPrice"], errors="coerce")
    transactions["CustomerID"] = transactions["CustomerID"].astype(str).str.replace(".0", "", regex=False)

    transactions = transactions.dropna(subset=["InvoiceNo", "StockCode", "InvoiceDate", "Quantity", "UnitPrice", "CustomerID"])
    transactions = transactions[transactions["Quantity"] > 0]
    transactions = transactions[transactions["UnitPrice"] > 0]
    transactions = transactions[~transactions["InvoiceNo"].astype(str).str.startswith("C")]

    customer_id_map = _surrogate_map(transactions["CustomerID"])
    product_id_map = _surrogate_map(transactions["StockCode"])
    order_id_map = _surrogate_map(transactions["InvoiceNo"])

    customer_profiles = (
        transactions.sort_values("InvoiceDate")
        .groupby("CustomerID", as_index=False)
        .agg(city=("Country", "first"), signup_date=("InvoiceDate", "min"))
    )
    customer_profiles["customer_id"] = customer_profiles["CustomerID"].map(customer_id_map)
    customer_profiles["name"] = customer_profiles["customer_id"].map(lambda value: f"Customer {value:05d}")
    customer_profiles["email"] = customer_profiles["CustomerID"].astype(str) + "@retail.local"
    customer_profiles["signup_date"] = customer_profiles["signup_date"].dt.date
    customers_out = customer_profiles[["customer_id", "name", "email", "city", "signup_date"]].copy()

    order_profiles = (
        transactions.sort_values("InvoiceDate")
        .groupby("InvoiceNo", as_index=False)
        .agg(CustomerID=("CustomerID", "first"), order_date=("InvoiceDate", "min"))
    )
    order_profiles["order_id"] = order_profiles["InvoiceNo"].map(order_id_map)
    order_profiles["customer_id"] = order_profiles["CustomerID"].map(customer_id_map)
    order_profiles["order_date"] = order_profiles["order_date"].dt.date
    orders_out = order_profiles[["order_id", "customer_id", "order_date"]].copy()

    products_out = (
        transactions.groupby("StockCode", as_index=False)
        .agg(product_name=("Description", "first"), price=("UnitPrice", "median"))
    )
    products_out["category"] = _infer_retail_category(products_out["product_name"])
    products_out["product_id"] = products_out["StockCode"].map(product_id_map)
    products_out = products_out[["product_id", "product_name", "category", "price"]].copy()

    order_items_out = transactions[["InvoiceNo", "StockCode", "Quantity", "UnitPrice"]].copy()
    order_items_out["order_item_id"] = range(1, len(order_items_out) + 1)
    order_items_out["order_id"] = order_items_out["InvoiceNo"].map(order_id_map)
    order_items_out["product_id"] = order_items_out["StockCode"].map(product_id_map)
    order_items_out["quantity"] = order_items_out["Quantity"].astype(int)
    order_items_out["price"] = order_items_out["UnitPrice"].round(2)
    order_items_out = order_items_out[["order_item_id", "order_id", "product_id", "quantity", "price"]].copy()

    notes = [
        "This Online Retail dataset is a single transaction table, so the adapter derives customers, products, orders, and order_items from it.",
        "Customer names and emails do not exist in the source, so the adapter generates stable placeholder values.",
        "Product category is inferred heuristically from the product description to support category-wise dashboard views.",
        "Cancelled invoices and negative quantities are excluded before warehouse loading.",
    ]

    return UploadedDataset(
        canonical_frames={
            "customers": customers_out,
            "products": products_out,
            "orders": orders_out,
            "order_items": order_items_out,
        },
        source_name="Online Retail transaction dataset",
        notes=notes,
    )


def _normalize_orders_details_dataset(raw_frames: Dict[str, pd.DataFrame]) -> UploadedDataset:
    normalized_lookup = {_normalize_name(name): frame for name, frame in raw_frames.items()}

    orders = None
    details = None
    targets = None
    for normalized_name, frame in normalized_lookup.items():
        if "list of orders" in normalized_name or "orders" in normalized_name:
            orders = frame
        if "order details" in normalized_name or "details" in normalized_name:
            details = frame
        if "sales target" in normalized_name or "target" in normalized_name:
            targets = frame

    if orders is None or details is None:
        raise UploadValidationError(
            "Separate Lists format expects either Olist-style files or files like 'List of Orders.csv' and 'Order Details.csv'."
        )

    orders = orders.copy()
    details = details.copy()

    _require_columns(orders, ["Order ID", "Order Date", "CustomerName", "State", "City"], "List of Orders")
    _require_columns(details, ["Order ID", "Amount", "Quantity", "Category", "Sub-Category"], "Order Details")

    orders["Order Date"] = pd.to_datetime(orders["Order Date"], errors="coerce", dayfirst=True)
    details["Amount"] = pd.to_numeric(details["Amount"], errors="coerce")
    details["Quantity"] = pd.to_numeric(details["Quantity"], errors="coerce")

    orders = orders.dropna(subset=["Order ID", "Order Date", "CustomerName"])
    details = details.dropna(subset=["Order ID", "Amount", "Quantity", "Category", "Sub-Category"])
    details = details[details["Quantity"] > 0]
    details = details[details["Amount"] > 0]

    customer_keys = orders["CustomerName"].astype(str) + "|" + orders["City"].astype(str)
    customer_id_map = _surrogate_map(customer_keys)
    order_id_map = _surrogate_map(orders["Order ID"])
    product_keys = details["Category"].astype(str) + "|" + details["Sub-Category"].astype(str)
    product_id_map = _surrogate_map(product_keys)

    orders["customer_key"] = customer_keys
    customer_profiles = (
        orders.sort_values("Order Date")
        .groupby("customer_key", as_index=False)
        .agg(
            name=("CustomerName", "first"),
            city=("City", "first"),
            signup_date=("Order Date", "min"),
        )
    )
    customer_profiles["customer_id"] = customer_profiles["customer_key"].map(customer_id_map)
    customer_profiles["email"] = customer_profiles["name"].astype(str).str.lower().str.replace(" ", ".", regex=False) + "@orders.local"
    customer_profiles["signup_date"] = customer_profiles["signup_date"].dt.date
    customers_out = customer_profiles[["customer_id", "name", "email", "city", "signup_date"]].copy()

    orders_out = orders[["Order ID", "customer_key", "Order Date"]].drop_duplicates().copy()
    orders_out["order_id"] = orders_out["Order ID"].map(order_id_map)
    orders_out["customer_id"] = orders_out["customer_key"].map(customer_id_map)
    orders_out["order_date"] = orders_out["Order Date"].dt.date
    orders_out = orders_out[["order_id", "customer_id", "order_date"]]

    details["product_key"] = details["Category"].astype(str) + "|" + details["Sub-Category"].astype(str)
    product_profiles = (
        details.groupby("product_key", as_index=False)
        .agg(
            category=("Category", "first"),
            product_name=("Sub-Category", "first"),
            price=("Amount", lambda values: values.median()),
            quantity=("Quantity", lambda values: values.median()),
        )
    )
    product_profiles["price"] = (product_profiles["price"] / product_profiles["quantity"]).round(2)
    product_profiles["product_id"] = product_profiles["product_key"].map(product_id_map)
    products_out = product_profiles[["product_id", "product_name", "category", "price"]].copy()

    order_items_out = details[["Order ID", "product_key", "Quantity", "Amount"]].copy()
    order_items_out["order_item_id"] = range(1, len(order_items_out) + 1)
    order_items_out["order_id"] = order_items_out["Order ID"].map(order_id_map)
    order_items_out["product_id"] = order_items_out["product_key"].map(product_id_map)
    order_items_out["quantity"] = order_items_out["Quantity"].astype(int)
    order_items_out["price"] = (order_items_out["Amount"] / order_items_out["Quantity"]).round(2)
    order_items_out = order_items_out[["order_item_id", "order_id", "product_id", "quantity", "price"]].copy()

    notes = [
        "This separate-list dataset provides orders and line-item details but no dedicated products table, so products are derived from Category + Sub-Category.",
        "Customer emails do not exist in the source, so the adapter generates placeholder values.",
    ]
    if targets is not None:
        notes.append("The uploaded Sales target file was detected but is not required for the warehouse fact and dimension tables.")

    return UploadedDataset(
        canonical_frames={
            "customers": customers_out,
            "products": products_out,
            "orders": orders_out,
            "order_items": order_items_out,
        },
        source_name="Separate list e-commerce dataset",
        notes=notes,
    )
