import os
import json
from datetime import datetime
import pika
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

BROKER_URL = os.getenv("BROKER_URL")
READ_DATABASE_URL = os.getenv("READ_DATABASE_URL")

engine = create_engine(READ_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


# -------------------------------------------------
# AUTO-CREATE READ DATABASE SCHEMA
# -------------------------------------------------
def initialize_read_schema():
    with engine.connect() as conn:
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS product_sales_view (
            product_id INTEGER PRIMARY KEY,
            total_quantity_sold INTEGER NOT NULL DEFAULT 0,
            total_revenue NUMERIC(12,2) NOT NULL DEFAULT 0,
            order_count INTEGER NOT NULL DEFAULT 0
        );
        """))

        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS category_metrics_view (
            category_name VARCHAR(255) PRIMARY KEY,
            total_revenue NUMERIC(12,2) NOT NULL DEFAULT 0,
            total_orders INTEGER NOT NULL DEFAULT 0
        );
        """))

        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS customer_ltv_view (
            customer_id INTEGER PRIMARY KEY,
            total_spent NUMERIC(12,2) NOT NULL DEFAULT 0,
            order_count INTEGER NOT NULL DEFAULT 0,
            last_order_date TIMESTAMP
        );
        """))

        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS hourly_sales_view (
            hour_timestamp TIMESTAMP PRIMARY KEY,
            total_orders INTEGER NOT NULL DEFAULT 0,
            total_revenue NUMERIC(12,2) NOT NULL DEFAULT 0
        );
        """))

        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS processed_events (
            event_id UUID PRIMARY KEY,
            processed_at TIMESTAMP NOT NULL DEFAULT NOW()
        );
        """))

        conn.commit()


# -------------------------------------------------
# PROCESS ORDER CREATED EVENT
# -------------------------------------------------
def process_order_created(event: dict, event_id: str):
    db: Session = SessionLocal()

    try:
        existing = db.execute(
            text("SELECT 1 FROM processed_events WHERE event_id = :id"),
            {"id": event_id}
        ).fetchone()

        if existing:
            return

        customer_id = event["customerId"]
        items = event["items"]
        total = event["total"]
        timestamp = datetime.fromisoformat(event["timestamp"])

        for item in items:
            revenue = item["quantity"] * item["price"]

            db.execute(text("""
                INSERT INTO product_sales_view (product_id, total_quantity_sold, total_revenue, order_count)
                VALUES (:pid, :qty, :rev, 1)
                ON CONFLICT (product_id)
                DO UPDATE SET
                    total_quantity_sold = product_sales_view.total_quantity_sold + :qty,
                    total_revenue = product_sales_view.total_revenue + :rev,
                    order_count = product_sales_view.order_count + 1
            """), {
                "pid": item["productId"],
                "qty": item["quantity"],
                "rev": revenue
            })

        db.execute(text("""
            INSERT INTO customer_ltv_view (customer_id, total_spent, order_count, last_order_date)
            VALUES (:cid, :total, 1, :ts)
            ON CONFLICT (customer_id)
            DO UPDATE SET
                total_spent = customer_ltv_view.total_spent + :total,
                order_count = customer_ltv_view.order_count + 1,
                last_order_date = :ts
        """), {
            "cid": customer_id,
            "total": total,
            "ts": timestamp
        })

        hour_timestamp = timestamp.replace(minute=0, second=0, microsecond=0)

        db.execute(text("""
            INSERT INTO hourly_sales_view (hour_timestamp, total_orders, total_revenue)
            VALUES (:ht, 1, :total)
            ON CONFLICT (hour_timestamp)
            DO UPDATE SET
                total_orders = hourly_sales_view.total_orders + 1,
                total_revenue = hourly_sales_view.total_revenue + :total
        """), {
            "ht": hour_timestamp,
            "total": total
        })

        db.execute(
            text("INSERT INTO processed_events (event_id) VALUES (:id)"),
            {"id": event_id}
        )

        db.commit()

    except Exception as e:
        db.rollback()
        print("Consumer error:", e)

    finally:
        db.close()


# -------------------------------------------------
# RABBITMQ CALLBACK
# -------------------------------------------------
def callback(ch, method, properties, body):
    event = json.loads(body)
    event_id = properties.message_id

    print("Received event:", event_id)

    process_order_created(event, event_id)

    ch.basic_ack(delivery_tag=method.delivery_tag)


# -------------------------------------------------
# START CONSUMER
# -------------------------------------------------
def start_consumer():
    initialize_read_schema()

    parameters = pika.URLParameters(BROKER_URL)
    connection = pika.BlockingConnection(parameters)
    channel = connection.channel()

    channel.exchange_declare(
        exchange="order-events",
        exchange_type="direct",
        durable=True
    )

    channel.queue_declare(queue="order-created-queue", durable=True)

    channel.queue_bind(
        exchange="order-events",
        queue="order-created-queue",
        routing_key="order.created"
    )

    channel.basic_consume(
        queue="order-created-queue",
        on_message_callback=callback
    )

    print("Consumer started and waiting for messages...")
    channel.start_consuming()


if __name__ == "__main__":
    start_consumer()