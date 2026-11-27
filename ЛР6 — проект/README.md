# Лабораторная работа № 6. Реализация GraphQL-интерфейса

Демонстрационный сервис доставки еды. В архиве есть реализация и материалы проверки разделов V–VII, включая код разделов II–IV, необходимый для запуска.

## Запуск

В каталоге с Dockerfile выполните:

```powershell
docker compose up --build -d
docker compose run --rm api python -m app.seed
docker compose ps
```

Откройте http://localhost:8000/graphql. В чистой базе начальные данные содержат рестораны 1–5, блюда 1–50 и заказы 1–100. Заказ 5 отменён, блюдо 11 относится к ресторану 2. Повторный запуск seed сохраняет уже загруженные данные.

## Проверка

В файле `checks/operations.graphql` собраны операции для GraphiQL. Переносите их по одной. Для операций с переменной `$id` подставьте в панели Variables идентификатор своего нового заказа, например `{"id":"101"}`.

Для подписки создайте отдельный заказ. Откройте подписку на его идентификатор в первой вкладке GraphiQL и дождитесь CREATED. Во второй вкладке выполните Accept, Ready и Deliver для того же заказа. Первая вкладка получит ACCEPTED, READY и DELIVERED, после чего подписка завершится.

`checks/verify.py` автоматически выполняет эти операции и сохраняет запросы и ответы в JSON. Требуется Python с пакетом websockets (он уже есть в зависимостях приложения):

```powershell
docker compose cp checks api:/app/checks
docker compose exec -T api python checks/verify.py --output /tmp/results.json
docker compose cp api:/tmp/results.json ./results.json
```

Проверка рассчитана на базу с данными seed. Каждый запуск добавляет демонстрационный заказ.

Состояния заказа: CREATED → ACCEPTED → READY → DELIVERED. Из CREATED и ACCEPTED допускается переход в CANCELLED с причиной. События подписки хранятся в очередях одного процесса, поэтому API запускается с одним worker.

Остановка контейнеров с сохранением данных: `docker compose down`.
