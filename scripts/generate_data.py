from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import json
import random
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings


FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Diya", "Saanvi", "Anaya", "Ishaan", "Riya", "Kabir", "Mira",
    "Arjun", "Nisha", "Neha", "Priya", "Rahul", "Karan", "Aisha", "Meera", "Tara", "Dev",
]
LAST_NAMES = [
    "Sharma", "Patel", "Verma", "Gupta", "Singh", "Khan", "Reddy", "Joshi", "Kapoor", "Das",
]
CITIES = [
    "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
]
CATEGORIES = {
    "Electronics": ["Wireless Earbuds", "Bluetooth Speaker", "Smart Watch", "Gaming Mouse", "USB-C Hub", "Tablet Stand"],
    "Fashion": ["Running Shoes", "Denim Jacket", "Cotton Kurta", "Leather Wallet", "Sports Cap", "Classic Saree"],
    "Home": ["Ceramic Mug", "Desk Lamp", "Air Purifier", "Storage Basket", "Wall Clock", "Floor Cushion"],
    "Beauty": ["Face Serum", "Sunscreen", "Lip Balm", "Hair Dryer", "Body Lotion", "Perfume Set"],
    "Books": ["Data Engineering 101", "SQL Deep Dive", "Python for Analysts", "Retail Strategy", "ML Basics", "Cloud Patterns"],
}


def build_customers(customer_count: int, rng: random.Random) -> pd.DataFrame:
    start_date = date(2023, 1, 1)
    rows = []
    for customer_id in range(1, customer_count + 1):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        signup_offset = rng.randint(0, 750)
        rows.append(
            {
                "customer_id": customer_id,
                "name": f"{first} {last}",
                "email": f"{first.lower()}.{last.lower()}{customer_id}@example.com",
                "city": rng.choice(CITIES),
                "signup_date": (start_date + timedelta(days=signup_offset)).isoformat(),
            }
        )

    rows.append(rows[4].copy())
    rows[7]["city"] = None
    return pd.DataFrame(rows)


def build_products(rng: random.Random) -> pd.DataFrame:
    rows = []
    product_id = 1001
    for category, product_names in CATEGORIES.items():
        for product_name in product_names:
            rows.append(
                {
                    "product_id": product_id,
                    "product_name": product_name,
                    "category": category,
                    "price": round(rng.uniform(8.0, 350.0), 2),
                }
            )
            product_id += 1

    rows.append(rows[2].copy())
    rows[5]["price"] = None
    return pd.DataFrame(rows)


def build_orders(customers: pd.DataFrame, order_count: int, rng: random.Random) -> pd.DataFrame:
    start_date = date(2025, 1, 1)
    rows = []
    customer_ids = customers["customer_id"].dropna().astype(int).tolist()
    for order_id in range(5001, 5001 + order_count):
        order_offset = rng.randint(0, 364)
        rows.append(
            {
                "order_id": order_id,
                "customer_id": rng.choice(customer_ids),
                "order_date": (start_date + timedelta(days=order_offset)).strftime("%Y/%m/%d" if order_id % 11 == 0 else "%Y-%m-%d"),
            }
        )

    rows.append(rows[10].copy())
    rows[20]["customer_id"] = None
    return pd.DataFrame(rows)


def build_order_items(orders: pd.DataFrame, products: pd.DataFrame, rng: random.Random) -> pd.DataFrame:
    rows = []
    order_item_id = 90001
    product_lookup = products.drop_duplicates(subset=["product_id"]).set_index("product_id")["price"].to_dict()
    product_ids = list(product_lookup.keys())

    for order in orders.drop_duplicates(subset=["order_id"]).itertuples(index=False):
        line_count = rng.randint(1, 4)
        selected_products = rng.sample(product_ids, k=line_count)
        for product_id in selected_products:
            base_price = product_lookup[product_id]
            if pd.isna(base_price):
                base_price = round(rng.uniform(10.0, 100.0), 2)
            price_multiplier = rng.choice([0.9, 0.95, 1.0, 1.0, 1.05])
            rows.append(
                {
                    "order_item_id": order_item_id,
                    "order_id": int(order.order_id),
                    "product_id": product_id,
                    "quantity": rng.randint(1, 5),
                    "price": round(float(base_price) * price_multiplier, 2),
                }
            )
            order_item_id += 1

    rows.append(rows[15].copy())
    rows[25]["quantity"] = None
    rows[35]["price"] = None
    return pd.DataFrame(rows)


def write_json_records(path: Path, frame: pd.DataFrame) -> None:
    path.write_text(json.dumps(frame.to_dict(orient="records"), indent=2), encoding="utf-8")


def main() -> None:
    rng = random.Random(42)
    settings = Settings.load()
    settings.raw_dir.mkdir(parents=True, exist_ok=True)

    customers = build_customers(customer_count=120, rng=rng)
    products = build_products(rng=rng)
    orders = build_orders(customers=customers, order_count=600, rng=rng)
    order_items = build_order_items(orders=orders, products=products, rng=rng)

    write_json_records(settings.raw_dir / "customers.json", customers)
    products.to_csv(settings.raw_dir / "products.csv", index=False)
    orders.to_csv(settings.raw_dir / "orders.csv", index=False)
    write_json_records(settings.raw_dir / "order_items.json", order_items)

    print(f"Generated raw datasets in {settings.raw_dir}")
    print(f"customers={len(customers)} products={len(products)} orders={len(orders)} order_items={len(order_items)}")


if __name__ == "__main__":
    main()
