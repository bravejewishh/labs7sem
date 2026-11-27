from asyncio import Queue
from collections import defaultdict
from dataclasses import dataclass

from .db import OrderStatus


@dataclass(frozen=True)
class OrderStatusChanged:
    order_id: int
    status: OrderStatus


_queues: dict[int, set[Queue[OrderStatusChanged]]] = defaultdict(set)


def subscribe(order_id: int) -> Queue[OrderStatusChanged]:
    queue: Queue[OrderStatusChanged] = Queue()
    _queues[order_id].add(queue)
    return queue


def unsubscribe(order_id: int, queue: Queue[OrderStatusChanged]) -> None:
    queues = _queues.get(order_id)
    if queues is not None:
        queues.discard(queue)
        if not queues:
            del _queues[order_id]


def publish(event: OrderStatusChanged) -> None:
    for queue in _queues.get(event.order_id, ()):
        queue.put_nowait(event)
