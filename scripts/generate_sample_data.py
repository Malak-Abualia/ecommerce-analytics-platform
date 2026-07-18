#!/usr/bin/env python3
"""Generate a small, realistic, reproducible sample dataset.

Writes customers.csv, products.csv, and orders.csv (order-line grain) into
data/raw/. Deterministic via a fixed random seed so CI, local dev, and the
sample dashboard all see the same data. Intentionally injects a handful of
"dirty" rows (bad email, negative price) that GE's suites are designed to
catch -- useful for demoing the validation gate in the README.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

COUNTRIES = ["US", "GB", "DE", "FR", "CA", "AU", "JP", "BR", "IN", "NL"]
CATEGORIES = ["electronics", "home", "apparel", "books", "toys", "sports", "beauty"]
STATUSES = ["pending", "paid", "shipped", "delivered", "cancelled", "refunded"]
STATUS_WEIGHTS = [0.05, 0.10, 0.15, 0.55, 0.10, 0.05]

FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Sam", "Jamie", "Drew", "Robin"]
LAST_NAMES = ["Smith", "Johnson", "Lee", "Brown", "Garcia", "Martinez", "Davis", "Clark", "Lewis", "Walker"]
PRODUCT_ADJECTIVES = ["Premium", "Compact", "Wireless", "Eco", "Pro", "Classic", "Ultra", "Smart"]
PRODUCT_NOUNS = ["Headphones", "Blender", "Backpack", "Notebook", "Sneakers", "Lamp", "Watch", "Speaker"]


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def generate_customers(n: int) -> list[dict]:
    customers = []
    for i in range(1, n + 1):
        customer_id = f"CUST{i:05d}"
        first, last = random.choice(FIRST_NAMES), random.choice(LAST_NAMES)
        email = f"{first.lower()}.{last.lower()}{i}@example.com"
        # Inject a couple of intentionally dirty rows to demo the GE gate.
        if i == n - 1:
            email = "not-an-email"
        customers.append(
            {
                "customer_id": customer_id,
                "email": email,
                "full_name": f"{first} {last}",
                "country": random.choice(COUNTRIES),
                "signup_date": random_date(datetime(2022, 1, 1), datetime(2024, 1, 1)).date().isoformat(),
            }
        )
    return customers


def generate_products(n: int) -> list[dict]:
    products = []
    for i in range(1, n + 1):
        product_id = f"PROD{i:05d}"
        name = f"{random.choice(PRODUCT_ADJECTIVES)} {random.choice(PRODUCT_NOUNS)}"
        price = round(random.uniform(5, 500), 2)
        if i == n:
            price = -10.00  # intentionally dirty row
        products.append(
            {
                "product_id": product_id,
                "sku": f"SKU-{i:06d}",
                "name": name,
                "category": random.choice(CATEGORIES),
                "unit_price": price,
            }
        )
    return products


def generate_orders(n_orders: int, customer_ids: list[str], product_rows: list[dict]) -> list[dict]:
    rows = []
    for i in range(1, n_orders + 1):
        order_id = f"ORD{i:06d}"
        customer_id = random.choice(customer_ids)
        order_date = random_date(datetime(2024, 1, 1), datetime(2024, 12, 31))
        status = random.choices(STATUSES, weights=STATUS_WEIGHTS, k=1)[0]
        n_lines = random.randint(1, 4)
        chosen_products = random.sample(product_rows, k=min(n_lines, len(product_rows)))
        for product in chosen_products:
            rows.append(
                {
                    "order_id": order_id,
                    "customer_id": customer_id,
                    "order_date": order_date.isoformat(),
                    "status": status,
                    "product_id": product["product_id"],
                    "quantity": random.randint(1, 5),
                    "unit_price": product["unit_price"] if product["unit_price"] > 0 else 9.99,
                }
            )
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows -> {path}")


def main() -> None:
    customers = generate_customers(200)
    products = generate_products(60)
    orders = generate_orders(500, [c["customer_id"] for c in customers], products)

    write_csv(OUTPUT_DIR / "customers.csv", customers)
    write_csv(OUTPUT_DIR / "products.csv", products)
    write_csv(OUTPUT_DIR / "orders.csv", orders)


if __name__ == "__main__":
    main()
