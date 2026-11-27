import argparse
import asyncio
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

from websockets import connect

OPERATIONS = {
    re.match(r"\w+ (\w+)", operation)[1]: operation
    for operation in Path(__file__).with_name("operations.graphql").read_text(
        encoding="utf-8"
    ).strip().split("\n\n")
}


async def verify(url):
    results = {}

    def execute(name, variables=None):
        body = {"query": OPERATIONS[name], "variables": variables or {}}
        request = Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            result = json.load(response)
        results[name] = {**body, "response": result}
        return result

    details = execute("OrderDetails")["data"]["order"]
    assert details["id"] == "1"
    assert len(details["restaurant"]["dishes"]) == 10 and len(details["items"]) == 2

    accepted = execute("Accepted")["data"]["orders"]
    assert len(accepted) >= 20 and all(row["status"] == "ACCEPTED" for row in accepted)

    created = execute("Create")["data"]["createOrder"]
    assert created["status"] == "CREATED" and created["total"] == "300.00"
    variables = {"id": created["id"]}
    watch = {"query": OPERATIONS["Watch"], "variables": variables}
    url_ws = url.replace("http", "ws", 1)

    async def receive(ws):
        return json.loads(await asyncio.wait_for(ws.recv(), timeout=10))

    async def subscribe(ws, payload):
        await ws.send(json.dumps({"type": "connection_init"}))
        assert (await receive(ws))["type"] == "connection_ack"
        await ws.send(json.dumps({"id": "1", "type": "subscribe", "payload": payload}))

    async with connect(url_ws, subprotocols=["graphql-transport-ws"]) as ws:
        await subscribe(ws, watch)
        initial = await receive(ws)
        assert initial["payload"]["data"]["orderStatusChanged"]["status"] == "CREATED"

        # All three writes are issued before consuming any new WebSocket message.
        for name, field, status in (
            ("Accept", "acceptOrder", "ACCEPTED"),
            ("Ready", "markOrderReady", "READY"),
            ("Deliver", "markOrderDelivered", "DELIVERED"),
        ):
            assert execute(name, variables)["data"][field]["status"] == status

        messages = [initial] + [await receive(ws) for _ in range(4)]
        assert [msg["type"] for msg in messages] == ["next"] * 4 + ["complete"]
        assert [
            msg["payload"]["data"]["orderStatusChanged"]["status"] for msg in messages[:-1]
        ] == ["CREATED", "ACCEPTED", "READY", "DELIVERED"]
        results["Watch"] = {**watch, "response": messages}

    async with connect(url_ws, subprotocols=["graphql-transport-ws"]) as ws:
        await subscribe(ws, watch)
        snapshot, complete = await receive(ws), await receive(ws)
        assert snapshot["payload"]["data"]["orderStatusChanged"]["status"] == "DELIVERED"
        assert complete["type"] == "complete"
        results["WatchCompleted"] = {**watch, "response": [snapshot, complete]}

    async with connect(url_ws, subprotocols=["graphql-transport-ws"]) as ws:
        missing = {**watch, "variables": {"id": "999999"}}
        await subscribe(ws, missing)
        message = await receive(ws)
        payload = message["payload"]
        errors = payload if isinstance(payload, list) else payload["errors"]
        assert errors[0]["extensions"]["code"] == "NOT_FOUND"
        results["WatchMissing"] = {**missing, "response": message}

    for name, field, code in (
        ("WrongRestaurant", "createOrder", "VALIDATION_ERROR"),
        ("BadTransition", "acceptOrder", "TRANSITION_NOT_ALLOWED"),
        ("Missing", "acceptOrder", "NOT_FOUND"),
    ):
        result = execute(name)
        assert result["data"][field] is None
        assert result["errors"][0]["extensions"]["code"] == code

    assert execute("CheckCancelled")["data"]["order"]["status"] == "CANCELLED"
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000/graphql")
    parser.add_argument("--output", type=Path, default=Path("results.json"))
    args = parser.parse_args()
    result = asyncio.run(verify(args.url))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(result)} scenarios. Results: {args.output}")
