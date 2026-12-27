# Лабораторная работа №9. Наблюдаемость сервиса кофейни

Запуск из папки lab9: `docker compose up -d --build`.
Сервис: http://localhost:8000/docs; Prometheus: http://localhost:9090/targets;
Grafana: http://localhost:3000/d/lab9-coffee.
Просмотр панели доступен локально в режиме Viewer. Не публикуйте порты Codespaces.
Генерация запросов: `python demo.py` (или `python demo.py 8` для графиков).
Логи: `docker compose logs app`. Оповещения: http://localhost:9090/alerts.
Остановка/запуск для проверки: `docker compose stop app`, `docker compose start app`.
При перезапуске приложения заказы в памяти теряются (по заданию).

Если 8000 занят другим проектом, создайте локальный `.env` с `APP_PORT=8009`:
в контейнере сохраняется порт 8000; для демонстрации используйте
`APP_PORT=8009 python demo.py`. Порт Grafana и Prometheus не меняется.
