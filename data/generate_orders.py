#!/usr/bin/env python3
"""
Deterministic synthetic order generator for TaskFlow Support Agent (Task 2).
Generates 25 fake order records in data/orders.csv with zero real customer data.
"""

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 42
NUM_ORDERS = 25
OUTPUT_PATH = Path(__file__).resolve().parent / "orders.csv"

FIRST_NAMES = [
    "Alex", "Maya", "Liam", "Priya", "Noah", "Zara", "Ethan", "Hana",
    "Lucas", "Nadia", "Omar", "Chloe", "Rohan", "Sofia", "Tariq",
    "Elena", "Daniel", "Aisha", "Kenji", "Fatima", "Mateo", "Leila",
    "Jonas", "Sara", "Bilal"
]

LAST_NAMES = [
    "Rivera", "Chen", "Patel", "Brooks", "Alvarez", "Kim", "Hassan",
    "Novak", "Singh", "Mercer", "Tanaka", "Malik", "Silva", "Kowalski",
    "Farooq", "Bennett", "Sato", "Reyes", "Lindqvist", "Okafor",
    "Diaz", "Park", "Niazi", "Vargas", "Iqbal"
]

PLANS = [
    ("Starter", "29.00"),
    ("Pro", "79.00"),
    ("Team", "199.00"),
    ("Enterprise", "499.00"),
]

STATUS_NOTES = {
    "active": [
        "Workspace provisioned and billing active",
        "Annual renewal completed without issues",
        "Seats activated and invoice emailed",
    ],
    "pending_payment": [
        "Awaiting 3D Secure card confirmation",
        "Bank wire transfer pending clearance",
    ],
    "processing": [
        "Provisioning workspace cluster and webhooks",
        "Syncing seat upgrades to billing portal",
    ],
    "failed": [
        "Card declined due to insufficient funds",
        "Payment gateway timeout during checkout",
    ],
    "cancelled": [
        "Cancelled by workspace admin before renewal",
        "Subscription cancelled within 14-day window",
    ],
    "refunded": [
        "Duplicate charge refunded to original card",
        "Full refund processed within 14-day policy",
    ],
}


def generate_orders(num_orders: int = NUM_ORDERS, seed: int = SEED) -> list[dict[str, str]]:
    rng = random.Random(seed)
    base_time = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    statuses = list(STATUS_NOTES.keys())
    orders: list[dict[str, str]] = []

    for i in range(num_orders):
        order_id = f"ORD-{1001 + i}"
        first = FIRST_NAMES[i % len(FIRST_NAMES)]
        last = LAST_NAMES[i % len(LAST_NAMES)]
        customer_name = f"{first} {last}"
        customer_email = f"{first.lower()}.{last.lower()}@example.com"

        plan_name, amount_usd = rng.choice(PLANS)
        status = statuses[i % len(statuses)] if i < len(statuses) else rng.choice(statuses)
        note = rng.choice(STATUS_NOTES[status])

        offset_hours = rng.randint(1, 240)
        last_update = (base_time + timedelta(hours=offset_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

        orders.append({
            "order_id": order_id,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "plan": plan_name,
            "status": status,
            "amount_usd": amount_usd,
            "last_update": last_update,
            "notes": note,
        })

    return orders


def main() -> None:
    rows = generate_orders()
    fieldnames = [
        "order_id",
        "customer_name",
        "customer_email",
        "plan",
        "status",
        "amount_usd",
        "last_update",
        "notes",
    ]
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} synthetic orders -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()