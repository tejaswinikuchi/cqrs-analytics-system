import os
import json
import time
from datetime import datetime

import pika
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Outbox

BROKER_URL = os.getenv("BROKER_URL")


def publish_events():
    while True:
        db: Session = SessionLocal()

        try:
            pending_events = db.query(Outbox).filter(
                Outbox.published_at.is_(None)
            ).all()

            if not pending_events:
                db.close()
                time.sleep(5)
                continue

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

            for event in pending_events:
                channel.basic_publish(
                    exchange="order-events",
                    routing_key="order.created",
                    body=json.dumps(event.payload),
                    properties=pika.BasicProperties(
                        delivery_mode=2,
                        message_id=str(event.id)
                    )
                )

                event.published_at = datetime.utcnow()

            db.commit()
            connection.close()

        except Exception as e:
            db.rollback()
            print("Publisher error:", e)

        finally:
            db.close()

        time.sleep(5)