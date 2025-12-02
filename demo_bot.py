# demo_bot.py
# Minimal async trading-bot prototype (mocked exchange)
import asyncio
import logging
import random
import time
from typing import Dict
from aiohttp import web, ClientSession

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOG = logging.getLogger("demo_bot")

# Simple in-memory state
ORDERS: Dict[str, dict] = {}
POSITIONS = {"size": 0}

# ==== Market feed (mock) ====
async def market_feed(queue: asyncio.Queue):
    """Mock websocket feed that emits price ticks."""
    price = 100.0
    while True:
        # simulate price drift
        price += random.uniform(-0.5, 0.5)
        tick = {"ts": time.time(), "price": round(price, 2)}
        await queue.put(tick)
        await asyncio.sleep(0.5)

# ==== Strategy ====
async def strategy_worker(queue: asyncio.Queue, order_queue: asyncio.Queue):
    short_ma = []
    long_ma = []
    while True:
        tick = await queue.get()
        price = tick["price"]
        short_ma.append(price)
        long_ma.append(price)
        if len(short_ma) > 5: short_ma.pop(0)
        if len(long_ma) > 20: long_ma.pop(0)

        # simple sma cross
        if len(short_ma) == 5 and len(long_ma) == 20:
            s = sum(short_ma) / len(short_ma)
            l = sum(long_ma) / len(long_ma)
            if s > l + 0.05 and POSITIONS["size"] <= 0:
                LOG.info("Signal: BUY")
                await order_queue.put({"side": "buy", "price": price, "size": 1})
            elif s < l - 0.05 and POSITIONS["size"] >= 0:
                LOG.info("Signal: SELL")
                await order_queue.put({"side": "sell", "price": price, "size": 1})
        queue.task_done()

# ==== Order manager (mocked external call) ====
async def send_order_to_exchange(session: ClientSession, order_payload: dict):
    """
    Mock an HTTP call to exchange. Randomly fails to demonstrate retries.
    """
    await asyncio.sleep(0.2)  # network
    if random.random() < 0.2:
        raise RuntimeError("Transient exchange error")
    # mock exchange response
    return {"exchange_order_id": f"ex-{int(time.time()*1000)}", "status": "open"}

async def order_manager(order_queue: asyncio.Queue, session: ClientSession):
    while True:
        req = await order_queue.get()
        client_id = f"cli-{int(time.time()*1000)}"
        ORDERS[client_id] = {"state": "pending", "req": req}
        # retry with backoff
        for attempt in range(1, 6):
            try:
                resp = await send_order_to_exchange(session, req)
                ORDERS[client_id].update({"state": "open", "resp": resp})
                # update position naive
                if req["side"] == "buy":
                    POSITIONS["size"] += req["size"]
                else:
                    POSITIONS["size"] -= req["size"]
                LOG.info("Order placed: %s -> %s", client_id, resp["exchange_order_id"])
                break
            except Exception as e:
                LOG.warning("Order %s attempt %d failed: %s", client_id, attempt, e)
                await asyncio.sleep(attempt * 0.5)
        else:
            ORDERS[client_id]["state"] = "failed"
            LOG.error("Order %s failed after retries", client_id)
        order_queue.task_done()

# ==== Health and metrics endpoint ====
async def health(request):
    return web.json_response({"status": "ok", "positions": POSITIONS, "orders": len(ORDERS)})

async def start_server():
    app = web.Application()
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8080)
    await site.start()
    LOG.info("HTTP server started at :8080")

# ==== Main ====
async def main():
    market_q = asyncio.Queue()
    order_q = asyncio.Queue()
    async with ClientSession() as session:
        tasks = [
            asyncio.create_task(market_feed(market_q)),
            asyncio.create_task(strategy_worker(market_q, order_q)),
            asyncio.create_task(order_manager(order_q, session)),
            asyncio.create_task(start_server())
        ]
        await asyncio.gather(*tasks)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        LOG.info("Shutting down")
