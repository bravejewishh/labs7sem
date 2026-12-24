def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}

def test_create_application(client):
    response = client.post(
        "/api/v1/applications", 
        json={"applicant_name": "Петров Петр Петрович"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "new"
    assert data["applicant_name"] == "Петров Петр Петрович"

def test_get_application(client, created_application):
    app_id = created_application["id"]
    response = client.get(f"/api/v1/applications/{app_id}")
    assert response.status_code == 200
    assert response.json()["id"] == app_id

def test_perform_action(client, created_application):
    app_id = created_application["id"]
    # Выполняем действие register (требует documents_complete=True)
    response = client.post(
        f"/api/v1/applications/{app_id}/actions/register",
        json={"documents_complete": True},
        headers={"X-Role": "secretary", "X-Actor": "Ivanova"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "registered"

def test_reject_invalid_action(client, created_application):
    app_id = created_application["id"]
    response = client.post(
        f"/api/v1/applications/{app_id}/actions/finalize_review",
        json={},
        headers={"X-Role": "system", "X-Actor": "scheduler"}
    )
    assert response.status_code == 409
    assert response.json()["error"] == "conflict"

def test_initial_status(created_application):
    assert created_application["status"] == "registered"
