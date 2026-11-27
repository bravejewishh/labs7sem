import os
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint, func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class OrderStatus(str, Enum):
    CREATED = "CREATED"
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class Base(DeclarativeBase):
    pass


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    address: Mapped[str]


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    name: Mapped[str]
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    customer_name: Mapped[str]
    delivery_address: Mapped[str]
    status: Mapped[str] = mapped_column(String(12))
    cancel_reason: Mapped[str | None] = mapped_column(String(200))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (UniqueConstraint("order_id", "dish_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"))
    quantity: Mapped[int]
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))


engine = create_async_engine(os.environ["DATABASE_URL"], echo=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as connection:
        # API startup and the seed command may initialize a fresh database together.
        await connection.execute(text("SELECT pg_advisory_xact_lock(6012026)"))
        await connection.run_sync(Base.metadata.create_all)


async def get_restaurant(id):
    async with session_factory() as session:
        return await session.get(Restaurant, id)


async def get_dish(id):
    async with session_factory() as session:
        return await session.get(Dish, id)


async def get_order(id):
    async with session_factory() as session:
        return await session.get(Order, id)


async def rows(statement):
    async with session_factory() as session:
        return list(await session.scalars(statement))


async def get_items(order_id):
    return await rows(select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id))


async def list_dishes(restaurant_id):
    return await rows(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))


async def list_restaurants():
    return await rows(select(Restaurant).order_by(Restaurant.id))


async def list_orders(status=None):
    query = select(Order)
    if status is not None:
        query = query.where(Order.status == status.value)
    return await rows(query.order_by(Order.created_at.desc(), Order.id.desc()))


async def get_restaurants(ids):
    return {row.id: row for row in await rows(select(Restaurant).where(Restaurant.id.in_(ids)))}


async def get_dishes(ids):
    return {row.id: row for row in await rows(select(Dish).where(Dish.id.in_(ids)))}


async def get_items_by_orders(order_ids):
    result = defaultdict(list)
    query = select(OrderItem).where(OrderItem.order_id.in_(order_ids)).order_by(OrderItem.id)
    for row in await rows(query):
        result[row.order_id].append(row)
    return dict(result)
