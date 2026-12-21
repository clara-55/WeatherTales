"""The web is served by the API itself. No database needed."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize("path, kind", [
    ("/", "text/html"),
    ("/static/style.css", "text/css"),
    ("/static/api.js", "javascript"),
    ("/static/auth.js", "javascript"),
    ("/static/map.js", "javascript"),
    ("/static/feedback.js", "javascript"),
    ("/static/profile.js", "javascript"),
    ("/static/admin.js", "javascript"),
    ("/static/app.js", "javascript"),
    ("/static/world.svg", "image/svg+xml"),
])
def test_web_is_served(path, kind):
    response = TestClient(app).get(path)
    assert response.status_code == 200
    assert kind in response.headers["content-type"]
