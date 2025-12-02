# Project Overview

This repository contains a small prototype trading bot demonstrating how I structure
async event-driven trading systems. This is not connected to a real exchange — the goal
is to show my approach to event flow, strategy processing, order management, and
reliability patterns.

# Small Trading Bot

A high-level overview of an example trading system designed for efficient and resilient automated trading operations.

## Purpose

This prototype demonstrates an async event-driven trading bot architecture,
including market event flow, a strategy worker, an order manager with retries,
and a basic health endpoint.

## Table of Contents

- [Components](#components)
- [Async Event Flow](#async-event-flow)
- [Example Libraries and Tools](#example-libraries-and-tools)
- [Order Execution Logic](#order-execution-logic)
- [Error Handling & Resiliency](#error-handling--resiliency)

## Components

- **Market Data Feed Handler**: Utilizes WebSocket with REST fallback to produce ticks and candles.
- **Strategy Engine**: Consumes market events and generates trading signals.
- **Order Manager**: Handles placing and canceling trades via exchange API, incorporating idempotency and retry mechanisms.
- **State Store**: Local database (SQLite/PostgreSQL) or Redis for managing positions and orders.
- **Worker/Task Queue**: Manages asynchronous tasks such as order sending and logging.
- **Monitoring & Dashboard**: Provides metrics and a health endpoint for system oversight.

## Async Event Flow

- The market feed (via async WebSocket) pushes messages into an `asyncio.Queue`.
- Processor tasks (one or more) pull events from the queue and update indicators.
- Upon signal generation, the strategy pushes an execution request to the Order Manager queue.
- The Order Manager applies rate-limiting, prepares signed requests, calls exchange APIs, persists order metadata, and publishes results to the event bus.
- Acknowledgement loop: Tracks exchange order IDs and reconciles fills on trade/cancel events.

## Example Libraries and Tools

- `asyncio`, `aiohttp`, `websockets` for asynchronous networking.
- `httpx` or `aiohttp` for REST API calls.
- `aioredis` or `asyncpg` for state management and locks as needed.
- `prometheus_client` for metrics and `/metrics` endpoint.
- `uvicorn` + `fastapi` for dashboard and health endpoints.

## Order Execution Logic

Key points for robust order execution:

- Use idempotency keys for POST orders (generated client-side).
- Wrap every external call in a retry policy with exponential backoff and circuit-breaker logic.
- Validate responses (status code and body) and persist both request and response.
- Maintain a local mapping of `client_order_id` to `exchange_order_id` for safe retries and reconciliation.
- Implement optimistic concurrency and cancel/replace semantics for order modifications.

## Error Handling & Resiliency

- Catch transport and API errors separately.
- On transient errors: Retry with backoff.
- On permanent errors (e.g., bad signature, insufficient funds): Surface to operator and stop retries.
- Use per-task exception handlers in asyncio to prevent silent task deaths; restart workers automatically.
- Add a "dead letter queue" for events that repeatedly fail, allowing later inspection.

## Endpoints

- GET /health – basic bot status

## How to Run

1. python3 -m venv venv && source venv/bin/activate
2. pip install -r requirements.txt
3. python demo_bot.py

## Notes

This is a mocked prototype (no real exchange calls). It demonstrates the
architecture I would use for a real trading bot and can be extended with
real exchange connectors, a GUI, and a dashboard.
