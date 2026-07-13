import os
import tempfile
import uuid

import pytest


TEST_DB = os.path.join(tempfile.gettempdir(), f"terra-test-{uuid.uuid4().hex}.db")
os.environ["TRACKER_DB_FILE"] = TEST_DB

from fastapi.testclient import TestClient

import app as app_module
from app import app


client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def account():
    response = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": "test@example.com", "password": "correct-horse-123"},
    )
    assert response.status_code == 201
    yield
    try:
        os.unlink(TEST_DB)
    except FileNotFoundError:
        pass


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_frontend_contains_account_and_integration_workflows():
    response = client.get("/")
    assert response.status_code == 200
    assert "Create your account" in response.text
    assert "Connect Google Sheets" in response.text


def test_dashboard_requires_authentication():
    anonymous = TestClient(app)
    response = anonymous.get("/api/dashboard")
    assert response.status_code == 401


def test_dashboard_has_sourced_emissions_and_actions():
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    body = response.json()
    assert body["emissions"]["total"] > 0
    assert len(body["actions"]) >= 1
    assert body["factor_catalog"]["selected_set"] == "malaysia_peninsular_2024"
    assert body["factor_catalog"]["factors"]["electricity"]["factor"] == 0.740


def test_change_grid_region_recalculates_electricity():
    before = client.get("/api/dashboard").json()["emissions"]["electricity"]
    response = client.patch("/api/profile", json={"factor_set": "malaysia_sarawak_2024"})
    assert response.status_code == 200
    assert response.json()["emissions"]["electricity"] < before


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


def test_logout_and_login():
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/dashboard").status_code == 401
    login = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "correct-horse-123"},
    )
    assert login.status_code == 200
    assert client.get("/api/dashboard").status_code == 200


def test_integration_writes_require_explicit_confirmation():
    response = client.post("/api/integrations/google-sheets", json={"confirmed": False})
    assert response.status_code == 400


def test_enabled_confirmation_still_requires_configured_composio(monkeypatch):
    monkeypatch.setenv("COMPOSIO_ENABLED", "false")
    response = client.post("/api/integrations/google-sheets", json={"confirmed": True})
    assert response.status_code == 503


def test_connection_setup_requires_enabled_composio(monkeypatch):
    monkeypatch.setenv("COMPOSIO_ENABLED", "false")
    response = client.post("/api/integrations/connect/google-sheets")
    assert response.status_code == 503


def test_connection_setup_returns_hosted_authorization_url(monkeypatch):
    monkeypatch.setenv("COMPOSIO_ENABLED", "true")
    monkeypatch.setenv("COMPOSIO_API_KEY", "test-key")
    monkeypatch.setattr(
        app_module,
        "connection_status",
        lambda _user_id: {"google_sheets": False, "slack": False},
    )
    monkeypatch.setattr(
        app_module,
        "create_connection_link",
        lambda _user_id, _integration, _callback_url: "https://connect.composio.test/session",
    )
    response = client.post("/api/integrations/connect/google-sheets")
    assert response.status_code == 200
    assert response.json()["redirect_url"].startswith("https://")


def test_action_fields_are_constrained():
    response = client.post(
        "/api/actions",
        json={"title": "Invalid action", "category": "unknown", "reduction": 1},
    )
    assert response.status_code == 422
