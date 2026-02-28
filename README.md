# CQRS & Event-Driven E-Commerce Analytics System
## Overview

This project implements a high-performance e-commerce analytics backend using:

CQRS (Command Query Responsibility Segregation)

Event-Driven Architecture

Transactional Outbox Pattern

RabbitMQ Message Broker

PostgreSQL (Write & Read Databases)

Docker & Docker Compose

The system separates write operations from read operations to improve scalability and performance while ensuring reliability through event-driven processing.

Architecture
# Components

## Command Service (Port 8080)

Handles write operations

Writes to primary database

Stores events in Outbox table

Publishes events to RabbitMQ

## Consumer Service

Listens to RabbitMQ

Processes events

Updates materialized read models

Ensures idempotency via processed_events table

## Query Service (Port 8081)

Exposes read-only analytics APIs

Reads from denormalized materialized views

## Write Database

products

orders

order_items

outbox

## Read Database

product_sales_view

category_metrics_view

customer_ltv_view

hourly_sales_view

processed_events

## RabbitMQ

Message broker for event delivery

# Key Design Patterns
## CQRS

Write model optimized for transactions

Read model optimized for analytics queries

Independent scaling capability

## Transactional Outbox Pattern

Events written to outbox table within same transaction as business data

Separate publisher ensures reliable event delivery

## Idempotent Consumers

Each event ID stored in processed_events

Prevents duplicate processing

Ensures at-least-once delivery safety

## Eventual Consistency

Read models updated asynchronously

/api/analytics/sync-status exposes replication lag

## Setup Instructions
### 1. Clone Repository
git clone <your-repo-url>
cd cqrs-analytics-system
### 2. Start System
docker-compose up --build

All services will start automatically.

### 3. Access Services

## Command Service:

http://localhost:8080/docs

## Query Service:

http://localhost:8081/docs

## RabbitMQ UI:

http://localhost:15672
Core APIs
## Create Product

POST /api/products

## Create Order

POST /api/orders

## Product Sales Analytics

GET /api/analytics/products/{productId}/sales

## Category Revenue

GET /api/analytics/categories/{category}/revenue

## Customer Lifetime Value

GET /api/analytics/customers/{customerId}/lifetime-value

## Sync Status

GET /api/analytics/sync-status

## Testing Eventual Consistency

Create product

Create order

Wait 5–10 seconds

Call analytics endpoint

Observe updated aggregated results

## Tech Stack

Python (FastAPI)

PostgreSQL

RabbitMQ

SQLAlchemy

Docker

Docker Compose

## Why CQRS?

CQRS enables:

Independent optimization of read & write workloads

Better scalability

Clear separation of concerns

Improved resilience in distributed systems

## Submission Configuration

submission.json provides:

{
  "commandServiceUrl": "http://localhost:8080",
  "queryServiceUrl": "http://localhost:8081"
}
## Author

CQRS Event-Driven Analytics Implementation
Backend & Distributed Systems Project

