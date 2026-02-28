import threading
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from decimal import Decimal
import uuid
from datetime import datetime

from .database import SessionLocal, Base, engine
from .models import Product, Order, OrderItem, Outbox
from .publisher import publish_events

app = FastAPI()


# ---------------------------
# AUTO-CREATE TABLES ON STARTUP
# ---------------------------
@app.on_event("startup")
def startup_event():
    # Create all write-side tables automatically
    Base.metadata.create_all(bind=engine)

    # Start outbox publisher thread
    thread = threading.Thread(target=publish_events, daemon=True)
    thread.start()


# ---------------------------
# DATABASE SESSION DEPENDENCY
# ---------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------
# HEALTH CHECK
# ---------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------
# CREATE PRODUCT
# ---------------------------
@app.post("/api/products", status_code=201)
def create_product(product: dict, db: Session = Depends(get_db)):
    new_product = Product(
        name=product["name"],
        category=product["category"],
        price=Decimal(str(product["price"])),
        stock=product["stock"]
    )

    db.add(new_product)
    db.commit()
    db.refresh(new_product)

    return {"productId": new_product.id}


# ---------------------------
# CREATE ORDER (WITH OUTBOX)
# ---------------------------
@app.post("/api/orders", status_code=201)
def create_order(order: dict, db: Session = Depends(get_db)):
    items = order["items"]
    customer_id = order["customerId"]

    total = Decimal("0.00")

    # Validate stock and calculate total
    for item in items:
        product = db.query(Product).filter(Product.id == item["productId"]).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        if product.stock < item["quantity"]:
            raise HTTPException(status_code=400, detail="Insufficient stock")

        total += Decimal(str(item["price"])) * item["quantity"]

    try:
        # Create order
        new_order = Order(
            customer_id=customer_id,
            total=total
        )
        db.add(new_order)
        db.flush()  # Get order ID before commit

        # Insert order items and reduce stock
        for item in items:
            product = db.query(Product).filter(Product.id == item["productId"]).first()

            order_item = OrderItem(
                order_id=new_order.id,
                product_id=item["productId"],
                quantity=item["quantity"],
                price=Decimal(str(item["price"]))
            )
            db.add(order_item)

            product.stock -= item["quantity"]

        # Create outbox event
        event_payload = {
            "eventType": "OrderCreated",
            "orderId": new_order.id,
            "customerId": customer_id,
            "items": items,
            "total": float(total),
            "timestamp": datetime.utcnow().isoformat()
        }

        outbox_event = Outbox(
            id=uuid.uuid4(),
            topic="order-events",
            payload=event_payload
        )

        db.add(outbox_event)

        db.commit()

        return {"orderId": new_order.id}

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))