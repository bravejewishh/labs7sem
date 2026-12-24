import time

import httpx

url = "http://127.0.0.1:8000"
for _ in range(60):
    try:
        if httpx.get(url + "/health").status_code == 200:
            break
    except httpx.RequestError:
        pass
    time.sleep(1)
else:
    raise SystemExit("Сервис недоступен")

api = url + "/api/v1/applications"
response = httpx.post(api, json={"applicant_name": "Иван Иванов"})
response.raise_for_status()
if response.status_code != 201:
    raise SystemExit("Ожидался код 201 при создании заявления")
app_id = response.json()["id"]
response = httpx.post(
    f"{api}/{app_id}/actions/register",
    headers={"X-Role": "secretary", "X-Actor": "Ivanova"},
    json={"documents_complete": True},
)
response.raise_for_status()
if response.json()["status"] != "registered":
    raise SystemExit("Заявление не зарегистрировано")
print("Заявление зарегистрировано")
