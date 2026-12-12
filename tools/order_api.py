import csv
import re
from pathlib import Path
from typing import Optional
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="TaskFlow Order Lookup API", version="1.0.0")

# Resolves to <project_root>/data/orders.csv assuming this file is in <project_root>/tools/order_api.py
# If you put order_api.py directly in the project root, change .parent.parent to .parent
BASE_DIR = Path(__file__).resolve().parent.parent
ORDERS_CSV = BASE_DIR / "data" / "orders.csv"

ORDER_ID_PATTERN = re.compile(r"^ORD-\d{4}$")

NEXT_STEP_MAP = {
    "pending": "Order is awaiting payment/confirmation. Advise the customer it will move to processing within 24 hours.",
    "processing": "Order is being prepared for dispatch. Share expected ship window (1-2 business days).",
    "shipped": "Order is in transit. Provide the tracking link and estimated delivery date.",
    "delivered": "Order has been delivered. Confirm receipt with the customer or offer return/support options.",
    "cancelled": "Order was cancelled. Confirm refund timeline (3-5 business days) or help place a new order.",
    "refunded": "Refund has been processed. Advise the customer to check their original payment method.",
    "pending_payment": "Order is awaiting 3D Secure or payment confirmation. Advise the customer to complete card verification or retry payment within 24 hours.",
}


class OrderLookupRequest(BaseModel):
    order_id: str


class OrderLookupResponse(BaseModel):
    found: bool
    order_id: str
    status: Optional[str] = None
    next_step: Optional[str] = None
    details: Optional[dict] = None
    error: Optional[str] = None


def load_orders() -> dict[str, dict]:
    if not ORDERS_CSV.exists():
        raise FileNotFoundError(f"Orders dataset not found at {ORDERS_CSV}")

    orders: dict[str, dict] = {}
    with ORDERS_CSV.open(mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Supports 'order_id' or 'id' column headers
            raw_id = (row.get("order_id") or row.get("id") or "").strip().upper()
            if raw_id:
                orders[raw_id] = {k.strip(): (v.strip() if v else "") for k, v in row.items()}
    return orders


def get_next_step(status: str) -> str:
    normalized = status.strip().lower()
    return NEXT_STEP_MAP.get(
        normalized,
        f"Current status is '{status}'. Review account notes or escalate to support if delayed.",
    )


@app.get("/health")
def health_check():
    return {"status": "ok", "dataset_exists": ORDERS_CSV.exists()}

HELP_CSV = BASE_DIR / "data" / "help_content.csv"

@app.get("/help-content")
def get_help_content(query: str = ""):
    if not HELP_CSV.exists():
        return {"error": f"Help dataset not found at {HELP_CSV}"}
    rows = []
    with HELP_CSV.open(mode="r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(dict(row))
    if not query.strip():
        return {"articles": rows}
    q = query.strip().lower()
    matched = [r for r in rows if any(q in str(v).lower() for v in r.values())]
    return {"articles": matched or rows}

@app.post("/order-status", response_model=OrderLookupResponse)
def lookup_order(payload: OrderLookupRequest):
    cleaned_id = payload.order_id.strip().upper()

    # 1. Validate format (e.g., rejects '12345' or empty strings cleanly)
    if not ORDER_ID_PATTERN.match(cleaned_id):
        return OrderLookupResponse(
            found=False,
            order_id=cleaned_id,
            error=f"Invalid order ID format '{payload.order_id}'. Expected format: ORD-XXXX (e.g., ORD-1002).",
        )

    # 2. Load dataset and check existence
    orders = load_orders()
    record = orders.get(cleaned_id)

    if not record:
        return OrderLookupResponse(
            found=False,
            order_id=cleaned_id,
            error=f"Order ID '{cleaned_id}' was not found in TaskFlow records. Ask the customer to verify their order number.",
        )

    status = record.get("status") or record.get("order_status") or "Unknown"
    return OrderLookupResponse(
        found=True,
        order_id=cleaned_id,
        status=status,
        next_step=get_next_step(status),
        details=record,
    )