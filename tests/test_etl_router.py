"""Access rules and parameter checks of /etl. No database needed: all of these fail before using it."""
import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.main import app

ENDPOINTS = [("POST", "run"), ("GET", "results"), ("GET", "history")]


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def login_as(role: str):
    app.dependency_overrides[get_current_user] = lambda: {"_id": "1", "role": role}


@pytest.mark.parametrize("method, action", ENDPOINTS)
def test_etl_needs_login(client, method, action):
    assert client.request(method, f"/etl/tmdb/{action}").status_code == 401


@pytest.mark.parametrize("method, action", ENDPOINTS)
def test_etl_is_forbidden_to_normal_users(client, method, action):
    login_as("user")
    assert client.request(method, f"/etl/tmdb/{action}").status_code == 403


@pytest.mark.parametrize("method, action", ENDPOINTS)
def test_unknown_source_is_404(client, method, action):
    login_as("admin")
    assert client.request(method, f"/etl/netflix/{action}").status_code == 404


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"skip": -1}])
def test_history_checks_its_pagination(client, params):
    login_as("admin")
    assert client.get("/etl/tmdb/history", params=params).status_code == 422
