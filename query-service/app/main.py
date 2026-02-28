from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
import os
from datetime import datetime

READ_DATABASE_URL = os.getenv("READ_DATABASE_URL")

engine = create_engine(READ_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

app = FastAPI()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
def health():
    return {"status": "ok"}


# 13. Product Sales Analytics
@app.get("/api/analytics/products/{productId}/sales")
def get_product_sales(productId: int, db: Session = Depends(get_db)):
    result = db.execute(
        text("SELECT * FROM product_sales_view WHERE product_id = :pid"),
        {"pid": productId}
    ).fetchone()

    if not result:
        raise HTTPException(status_code=404, detail="Product not found")

    row = dict(result._mapping)

    return {
        "productId": row["product_id"],
        "totalQuantitySold": row["total_quantity_sold"],
        "totalRevenue": float(row["total_revenue"]),
        "orderCount": row["order_count"]
    }


# 14. Category Revenue Analytics
@app.get("/api/analytics/categories/{category}/revenue")
def get_category_revenue(category: str, db: Session = Depends(get_db)):
    result = db.execute(
        text("SELECT * FROM category_metrics_view WHERE category_name = :cat"),
        {"cat": category}
    ).fetchone()

    if not result:
        raise HTTPException(status_code=404, detail="Category not found")

    row = dict(result._mapping)

    return {
        "category": row["category_name"],
        "totalRevenue": float(row["total_revenue"]),
        "totalOrders": row["total_orders"]
    }


# 15. Customer Lifetime Value
@app.get("/api/analytics/customers/{customerId}/lifetime-value")
def get_customer_ltv(customerId: int, db: Session = Depends(get_db)):
    result = db.execute(
        text("SELECT * FROM customer_ltv_view WHERE customer_id = :cid"),
        {"cid": customerId}
    ).fetchone()

    if not result:
        raise HTTPException(status_code=404, detail="Customer not found")

    row = dict(result._mapping)

    return {
        "customerId": row["customer_id"],
        "totalSpent": float(row["total_spent"]),
        "orderCount": row["order_count"],
        "lastOrderDate": row["last_order_date"].isoformat()
    }


# 16. Sync Status Endpoint
@app.get("/api/analytics/sync-status")
def sync_status(db: Session = Depends(get_db)):
    result = db.execute(
        text("SELECT MAX(processed_at) FROM processed_events")
    ).fetchone()

    last_processed = result[0]

    if last_processed:
        lag = (datetime.utcnow() - last_processed).total_seconds()
        return {
            "lastProcessedEventTimestamp": last_processed.isoformat(),
            "lagSeconds": int(lag)
        }

    return {
        "lastProcessedEventTimestamp": None,
        "lagSeconds": None
    }