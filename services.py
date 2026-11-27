from contextlib import asynccontextmanager
from dataclasses import dataclass
from decimal import Decimal
from asyncio import Lock

from sqlalchemy import select

from . import db, events
from .db import OrderStatus as Status


class NotFound(Exception):
    pass


class TransitionNotAllowed(Exception):
    pass


class OrderValidationError(Exception):
    pass


@dataclass
class LockEntry:
    lock: Lock
    users: int = 0


_order_locks: dict[int, LockEntry] = {}


@asynccontextmanager
async def order_lock(order_id):
    entry = _order_locks.setdefault(order_id, LockEntry(Lock()))
    entry.users += 1
    try:
        async with entry.lock:
            yield
    finally:
        entry.users -= 1
        if entry.users == 0:
            del _order_locks[order_id]


async def create_order(restaurant_id, customer_name, delivery_address, items):
    if not 1 <= len(items) <= 10:
        raise OrderValidationError("В заказе должно быть от 1 до 10 позиций")
    ids = [dish_id for dish_id, _ in items]
    if len(set(ids)) != len(ids):
        raise OrderValidationError("Блюда в заказе не должны повторяться")
    if any(not 1 <= quantity <= 20 for _, quantity in items):
        raise OrderValidationError("Количество порций должно быть от 1 до 20")
    if not customer_name.strip() or not delivery_address.strip():
        raise OrderValidationError("Укажите имя и адрес доставки")

    async with db.session_factory.begin() as session:
        if await session.get(db.Restaurant, restaurant_id) is None:
            raise NotFound(f"Ресторан {restaurant_id} не найден")
        dishes = {dish.id: dish for dish in await session.scalars(
            select(db.Dish).where(db.Dish.id.in_(ids))
        )}
        total = Decimal("0.00")
        for dish_id, quantity in items:
            dish = dishes.get(dish_id)
            if dish is None:
                raise NotFound(f"Блюдо {dish_id} не найдено")
            if dish.restaurant_id != restaurant_id:
                raise OrderValidationError(f"Блюдо {dish_id} относится к другому ресторану")
            total += dish.price * quantity

        order = db.Order(
            restaurant_id=restaurant_id, customer_name=customer_name.strip(),
            delivery_address=delivery_address.strip(), status=Status.CREATED.value, total=total,
        )
        session.add(order)
        await session.flush()
        session.add_all([
            db.OrderItem(order_id=order.id, dish_id=dish_id, quantity=quantity,
                         price=dishes[dish_id].price)
            for dish_id, quantity in items
        ])
    events.publish(events.OrderStatusChanged(order.id, Status.CREATED))
    return order


async def transition(order_id, event_name, allowed, target, reason=None):
    async with order_lock(order_id):
        async with db.session_factory.begin() as session:
            order = await session.get(db.Order, order_id, with_for_update=True)
            if order is None:
                raise NotFound(f"Заказ {order_id} не найден")
            if Status(order.status) not in allowed:
                raise TransitionNotAllowed(f"Событие {event_name} недопустимо в состоянии {order.status}")
            order.status = target.value
            order.cancel_reason = reason
        events.publish(events.OrderStatusChanged(order_id, target))
    return order


async def accept(order_id):
    return await transition(order_id, "accept", (Status.CREATED,), Status.ACCEPTED)


async def mark_ready(order_id):
    return await transition(order_id, "mark_ready", (Status.ACCEPTED,), Status.READY)


async def mark_delivered(order_id):
    return await transition(order_id, "mark_delivered", (Status.READY,), Status.DELIVERED)


async def cancel(order_id, reason):
    reason = reason.strip()
    if not 3 <= len(reason) <= 200:
        raise OrderValidationError("Причина отмены должна содержать от 3 до 200 символов")
    return await transition(order_id, "cancel", (Status.CREATED, Status.ACCEPTED), Status.CANCELLED, reason)
