import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

app = FastAPI(title="Кофейня")

PRICES = {"espresso": 150, "cappuccino": 220, "tea": 120}
orders: dict[UUID, dict] = {}


class OrderRequest(BaseModel):
    drink: Literal["espresso", "cappuccino", "tea"]
    quantity: int = Field(ge=1, le=10, strict=True)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(
                    record.created, tz=timezone.utc
                ).isoformat(),
                "level": record.levelname,
                "event": record.getMessage(),
                "order_id": getattr(record, "order_id", None),
            },
            ensure_ascii=False,
        )


logger = logging.getLogger("coffee")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logger.handlers = [handler]
logger.propagate = False

HTTP_REQUESTS = Counter(
    "http_requests_total", "HTTP-запросы", ["method", "path", "status"]
)
HTTP_DURATION = Histogram(
    "http_request_duration_seconds", "Длительность HTTP-запроса",
    ["method", "path"],
    buckets=(0.01, 0.05, 0.1, 0.2, 0.22, 0.25, 0.5, 1, 2.5, 5),
)
ORDERS_CREATED = Counter(
    "orders_created_total", "Созданные заказы", ["drink"]
)
ORDERS_IN_PROGRESS = Gauge(
    "orders_in_progress", "Заказы в обработке"
)

# Начальные ряды нужны для корректного вычисления rate при первых запросах.
for drink in PRICES:
    ORDERS_CREATED.labels(drink)
for path in ("/orders", "/orders/{order_id}/complete"):
    for status in ("201", "200", "422", "404", "409"):
        HTTP_REQUESTS.labels("POST", path, status)
    HTTP_DURATION.labels("POST", path)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    if request.url.path in {"/health", "/metrics"}:
        return await call_next(request)

    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        HTTP_REQUESTS.labels(request.method, path, str(status)).inc()
        HTTP_DURATION.labels(request.method, path).observe(
            time.perf_counter() - start
        )


async def pay():
    await asyncio.sleep(0.2)


@app.post("/orders", status_code=201)
async def create_order(data: OrderRequest):
    order_id = uuid4()
    await pay()
    order = {
        "id": str(order_id),
        "drink": data.drink,
        "quantity": data.quantity,
        "total": PRICES[data.drink] * data.quantity,
        "status": "in_progress",
    }
    orders[order_id] = order
    ORDERS_CREATED.labels(data.drink).inc()
    ORDERS_IN_PROGRESS.inc()
    logger.info("order_created", extra={"order_id": str(order_id)})
    return order


@app.post("/orders/{order_id}/complete")
async def complete_order(order_id: UUID):
    order = orders.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order["status"] == "completed":
        raise HTTPException(status_code=409, detail="Заказ уже выполнен")
    order["status"] = "completed"
    ORDERS_IN_PROGRESS.dec()
    logger.info("order_completed", extra={"order_id": str(order_id)})
    return order


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
