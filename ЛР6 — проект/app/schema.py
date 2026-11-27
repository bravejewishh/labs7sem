import logging
from collections.abc import AsyncGenerator
from datetime import datetime
from decimal import Decimal

import strawberry
from graphql import GraphQLError
from strawberry.dataloader import DataLoader
from strawberry.types import Info

from . import db, events, services

OrderStatus = strawberry.enum(db.OrderStatus)
FINAL_STATES = {OrderStatus.CANCELLED, OrderStatus.DELIVERED}
ERROR_CODES = {
    services.NotFound: "NOT_FOUND",
    services.TransitionNotAllowed: "TRANSITION_NOT_ALLOWED",
    services.OrderValidationError: "VALIDATION_ERROR",
}
logger = logging.getLogger(__name__)


def parse_id(value: strawberry.ID) -> int:
    try:
        # PostgreSQL INTEGER identifiers fit in a signed 32-bit integer.
        number = int(value)
        if 1 <= number <= 2_147_483_647:
            return number
    except ValueError:
        pass
    raise services.OrderValidationError("Идентификатор должен быть положительным целым числом")


async def context_getter():
    async def restaurants(keys):
        values = await db.get_restaurants(keys)
        return [values.get(key) for key in keys]

    async def dishes(keys):
        values = await db.get_dishes(keys)
        return [values.get(key) for key in keys]

    async def items(keys):
        values = await db.get_items_by_orders(keys)
        return [values.get(key, []) for key in keys]

    return {"restaurants": DataLoader(load_fn=restaurants),
            "dishes": DataLoader(load_fn=dishes), "items": DataLoader(load_fn=items)}


@strawberry.type
class Restaurant:
    id: strawberry.ID
    name: str
    address: str

    @strawberry.field
    async def dishes(self) -> list["Dish"]:
        return [dish_view(row) for row in await db.list_dishes(int(self.id))]


@strawberry.type
class Dish:
    id: strawberry.ID
    name: str
    price: Decimal
    restaurant_id: strawberry.Private[int]

    @strawberry.field
    async def restaurant(self, info: Info) -> Restaurant:
        return restaurant_view(await info.context["restaurants"].load(self.restaurant_id))


@strawberry.type
class OrderItem:
    dish_id: strawberry.Private[int]
    quantity: int
    price: Decimal

    @strawberry.field
    def amount(self) -> Decimal:
        return self.quantity * self.price

    @strawberry.field
    async def dish(self, info: Info) -> Dish:
        return dish_view(await info.context["dishes"].load(self.dish_id))


@strawberry.type
class Order:
    id: strawberry.ID
    status: OrderStatus
    total: Decimal
    created_at: datetime
    customer_name: str
    delivery_address: str
    cancel_reason: str | None
    restaurant_id: strawberry.Private[int]

    @strawberry.field
    async def restaurant(self, info: Info) -> Restaurant:
        return restaurant_view(await info.context["restaurants"].load(self.restaurant_id))

    @strawberry.field
    async def items(self, info: Info) -> list[OrderItem]:
        return [
            OrderItem(dish_id=row.dish_id, quantity=row.quantity, price=row.price)
            for row in await info.context["items"].load(int(self.id))
        ]


def restaurant_view(row):
    return Restaurant(id=strawberry.ID(str(row.id)), name=row.name, address=row.address)


def dish_view(row):
    return Dish(id=strawberry.ID(str(row.id)), name=row.name, price=row.price,
                restaurant_id=row.restaurant_id)


def order_view(row, status=None):
    return Order(
        id=strawberry.ID(str(row.id)), status=status or OrderStatus(row.status),
        total=row.total, created_at=row.created_at, customer_name=row.customer_name,
        delivery_address=row.delivery_address,
        cancel_reason=row.cancel_reason if status in (None, OrderStatus.CANCELLED) else None,
        restaurant_id=row.restaurant_id,
    )


@strawberry.input
class CreateOrderItemInput:
    dish_id: strawberry.ID
    quantity: int


@strawberry.input
class CreateOrderInput:
    restaurant_id: strawberry.ID
    customer_name: str
    delivery_address: str
    items: list[CreateOrderItemInput]


def graphql_error(error):
    code = ERROR_CODES.get(type(error))
    if code is not None:
        return GraphQLError(str(error), extensions={"code": code})
    logger.exception("Unexpected GraphQL error")
    return GraphQLError("Internal error", extensions={"code": "INTERNAL_ERROR"})


@strawberry.type
class Query:
    @strawberry.field
    async def order(self, id: strawberry.ID) -> Order | None:
        try:
            row = await db.get_order(parse_id(id))
            return order_view(row) if row is not None else None
        except Exception as error:
            raise graphql_error(error) from error

    @strawberry.field
    async def orders(self, status: OrderStatus | None = None) -> list[Order]:
        return [order_view(row) for row in await db.list_orders(status)]

    @strawberry.field
    async def restaurants(self) -> list[Restaurant]:
        return [restaurant_view(row) for row in await db.list_restaurants()]


async def change(operation, id, *args):
    try:
        return order_view(await operation(parse_id(id), *args))
    except Exception as error:
        raise graphql_error(error) from error


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_order(self, input: CreateOrderInput) -> Order | None:
        try:
            row = await services.create_order(
                parse_id(input.restaurant_id), input.customer_name, input.delivery_address,
                [(parse_id(item.dish_id), item.quantity) for item in input.items],
            )
            return order_view(row)
        except Exception as error:
            raise graphql_error(error) from error

    @strawberry.mutation
    async def accept_order(self, id: strawberry.ID) -> Order | None:
        return await change(services.accept, id)

    @strawberry.mutation
    async def mark_order_ready(self, id: strawberry.ID) -> Order | None:
        return await change(services.mark_ready, id)

    @strawberry.mutation
    async def mark_order_delivered(self, id: strawberry.ID) -> Order | None:
        return await change(services.mark_delivered, id)

    @strawberry.mutation
    async def cancel_order(self, id: strawberry.ID, reason: str) -> Order | None:
        return await change(services.cancel, id, reason)


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def order_status_changed(self, order_id: strawberry.ID) -> AsyncGenerator[Order | None, None]:
        try:
            id = parse_id(order_id)
            # Get the snapshot and register its queue under the same lock as mutations.
            async with services.order_lock(id):
                row = await db.get_order(id)
                if row is None:
                    raise services.NotFound(f"Заказ {id} не найден")
                initial = OrderStatus(row.status)
                queue = None if initial in FINAL_STATES else events.subscribe(id)
        except Exception as error:
            raise graphql_error(error) from error

        if queue is None:
            yield order_view(row)
            return
        try:
            yield order_view(row)
            while True:
                event = await queue.get()
                # Use the event status even when a later commit has already happened.
                current = await db.get_order(id) if event.status == OrderStatus.CANCELLED else row
                yield order_view(current, event.status)
                if event.status in FINAL_STATES:
                    return
        finally:
            events.unsubscribe(id, queue)


schema = strawberry.Schema(query=Query, mutation=Mutation, subscription=Subscription)
