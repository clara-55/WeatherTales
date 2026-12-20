"""What the user gets when Open-Meteo or the database is down. No network and no database needed."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from app.clients.http import ExternalAPIError
from app.etl import weather
from app.main import app
from app.recommendations import router as recommendations_router


def open_meteo_down(monkeypatch, cached: dict | None) -> list[dict]:
    """Fake a cache with that content and a failing Open-Meteo. Returns the options of each call."""
    calls = []

    async def find_one(*args):
        return cached

    async def failing_get_json(url, params=None, **options):
        calls.append(options)
        raise ExternalAPIError("down")

    monkeypatch.setattr(weather, "db", SimpleNamespace(weather_cache=SimpleNamespace(find_one=find_one)))
    monkeypatch.setattr(weather, "get_json", failing_get_json)
    return calls


def test_old_copy_is_served_after_one_quick_try(monkeypatch):
    three_hours_ago = datetime.now(timezone.utc) - timedelta(hours=3)
    cached = {"region_key": "41.50_0.50", "temperature": 8.5, "weather_code": 3, "fetched_at": three_hours_ago}
    calls = open_meteo_down(monkeypatch, cached)
    result = asyncio.run(weather.get_weather(41.617, 0.62))
    assert (result["cache"], result["age_minutes"]) == ("stale", 180)
    assert calls == [{"attempts": 1, "timeout": 2}]


def test_without_a_copy_it_fails_after_the_normal_retries(monkeypatch):
    calls = open_meteo_down(monkeypatch, None)
    with pytest.raises(ExternalAPIError):
        asyncio.run(weather.get_weather(41.617, 0.62))
    assert calls == [{}]


def test_database_down_is_503_with_our_error_format(monkeypatch):
    async def no_database(lat, lon):
        raise ServerSelectionTimeoutError("no nodes")

    monkeypatch.setattr(recommendations_router, "get_weather", no_database)
    response = TestClient(app).get("/recommendations", params={"lat": 41.6, "lon": 0.6})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
