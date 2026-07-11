import os

os.environ["TRACKER_DATA_FILE"] = "/tmp/climate-action-tracker-test.json"

from fastapi.testclient import TestClient

from app import app


client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_has_emissions_and_actions():
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    body = response.json()
    assert body["emissions"]["total"] > 0
    assert len(body["actions"]) >= 1


def test_add_and_update_action():
    created = client.post(
        "/api/actions",
        json={
            "title": "Test efficient cooling schedule",
            "category": "electricity",
            "reduction": 0.2,
            "cost": "low",
            "effort": "low",
            "owner": "Test owner",
        },
    )
    assert created.status_code == 201
    action_id = created.json()["id"]
    updated = client.patch(f"/api/actions/{action_id}", json={"status": "done", "evidence": "meter data"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "done"
