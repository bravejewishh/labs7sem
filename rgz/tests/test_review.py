import pytest


@pytest.mark.parametrize("score, expected", [(4.5, "approved"), (4, "rejected")])
def test_finalize_review(client, score, expected):
    url = "/api/v1/applications"
    response = client.post(url, json={"applicant_name": "Иван Иванов"})
    url += "/" + response.json()["id"]

    def act(action, role, **data):
        return client.post(
            f"{url}/actions/{action}", json=data,
            headers={"X-Role": role, "X-Actor": "Test"},
        )

    assert act("register", "secretary", documents_complete=True).status_code == 200
    assert act("start_review", "system").status_code == 200
    assert act("finalize_review", "system", total_score=score).status_code == 422
    assert act("check_grade", "commission").status_code == 200
    assert act("check_achievements", "commission").status_code == 200
    assert act("finalize_review", "system").status_code == 422

    history = client.get(url + "/history").json()
    for role in ("applicant", "secretary", "commission"):
        response = act("finalize_review", role, total_score=score)
        assert response.status_code == 403
        assert response.json()["error"] == "forbidden"
    assert client.get(url + "/history").json() == history
    assert client.get(url).json()["status"] == "under_review"

    response = act("finalize_review", "system", total_score=score)
    assert response.status_code == 200
    assert response.json()["status"] == expected
