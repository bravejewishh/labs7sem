import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, text

from . import db

RESTAURANTS = ["Сытый город", "Тёплый хлеб", "Лист и зёрна", "Море вкуса", "Домашний обед"]
DISHES = ["Салат", "Суп", "Рис с овощами", "Картофель", "Паста",
          "Курица", "Гречка", "Пирог", "Компот", "Чай"]


async def seed():
    try:
        await db.init_db()
        async with db.session_factory.begin() as session:
            await session.execute(text("LOCK TABLE restaurants IN SHARE ROW EXCLUSIVE MODE"))
            if await session.scalar(select(db.Restaurant.id).limit(1)) is not None:
                print("База уже содержит данные. Заполнение пропущено.")
                return

            restaurants = [
                db.Restaurant(name=name, address=f"ул. Центральная, {n + 1}")
                for n, name in enumerate(RESTAURANTS)
            ]
            session.add_all(restaurants)
            await session.flush()

            menus = []
            for n, restaurant in enumerate(restaurants):
                menu = [
                    db.Dish(restaurant_id=restaurant.id, name=name,
                            price=Decimal(150 + index * 35 + n * 10))
                    for index, name in enumerate(DISHES)
                ]
                menus.append(menu)
                session.add_all(menu)
            await session.flush()

            statuses = list(db.OrderStatus)
            start = datetime(2026, 11, 26, 5, tzinfo=timezone.utc)
            orders = []
            for n in range(100):
                restaurant_index = n // 5 % len(restaurants)
                status = statuses[n % len(statuses)]
                menu = menus[restaurant_index]
                first = n % len(menu)
                parts = [(menu[first], n % 3 + 1), (menu[(first + 1) % len(menu)], 1)]
                order = db.Order(
                    restaurant_id=restaurants[restaurant_index].id,
                    customer_name=f"Клиент {n + 1}", delivery_address=f"ул. Лесная, {n + 1}",
                    status=status.value, cancel_reason="Клиент отменил заказ"
                    if status == db.OrderStatus.CANCELLED else None,
                    total=sum(dish.price * quantity for dish, quantity in parts),
                    created_at=start + timedelta(minutes=n),
                )
                orders.append((order, parts))
                session.add(order)
            await session.flush()

            session.add_all([
                db.OrderItem(order_id=order.id, dish_id=dish.id, quantity=quantity, price=dish.price)
                for order, parts in orders for dish, quantity in parts
            ])
        print("Добавлены 5 ресторанов, 50 блюд и 100 заказов.")
    finally:
        await db.engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
