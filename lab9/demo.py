"""Демонстрационные запросы к работающему сервису."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4

BASE = "http://127.0.0.1:" + os.environ.get("APP_PORT", "8000")


def request(path, data=None, method="POST"):
    req = urllib.request.Request(
        BASE + path,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def batch():
    ids = []
    for drink, quantity in [
        ("espresso", 2), ("cappuccino", 1), ("tea", 3),
        ("espresso", 1), ("cappuccino", 2),
    ]:
        code, result = request("/orders", {"drink": drink, "quantity": quantity})
        assert code == 201 and result["status"] == "in_progress"
        assert result["total"] == {"espresso": 150, "cappuccino": 220, "tea": 120}[drink] * quantity
        print(f"POST /orders -> {code} | {drink} x{quantity} | {result['total']} RUB | {result['id']}")
        ids.append(result["id"])
    for order_id in ids[:3]:
        code, result = request(f"/orders/{order_id}/complete")
        assert code == 200 and result["status"] == "completed"
        print(f"POST /orders/{order_id}/complete -> {code} | completed")
    assert request(f"/orders/{ids[0]}/complete")[0] == 409
    assert request(f"/orders/{uuid4()}/complete")[0] == 404
    assert request("/orders", {"drink": "tea", "quantity": 0})[0] == 422
    assert request("/orders", {"drink": "juice", "quantity": 1})[0] == 422
    assert request("/health", method="GET") == (200, {"status": "ok"})
    print("Проверены: 409, 404, 422, /health 200.")
    print("ID выполненного заказа:", ids[0])
    return ids[0]


if __name__ == "__main__":
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    for _ in range(repeats):
        batch()
        if repeats > 1:
            time.sleep(8)
