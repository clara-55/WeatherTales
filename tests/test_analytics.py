from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.analytics.router import (
    _validate_date_range,
    analytics_map,
    upcoming_holidays,
)


class FakeCursor:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, *_args, **_kwargs):
        return self

    def skip(self, n):
        self._docs = self._docs[n:]
        return self

    def limit(self, n):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, _length):
        return list(self._docs)


class FakeCollection:
    def __init__(self, docs=None):
        self._docs = list(docs or [])

    def find(self, *_args, **_kwargs):
        return FakeCursor(self._docs)

    async def count_documents(self, _query):
        return len(self._docs)


class FakeDB:
    def __init__(
        self,
        weather=None,
        movies=None,
        books=None,
        holidays=None,
        precalc=None,
        collections=None,
    ):
        self.weather_cache = FakeCollection(weather)
        self.movies = FakeCollection(movies)
        self.books = FakeCollection(books)
        self.holidays = FakeCollection(holidays)
        self.recommendations_precalc = FakeCollection(precalc)
        self._collections = list(collections or [])

    async def list_collection_names(self):
        return list(self._collections)


def test_validate_date_range_normalizes_naive_and_aware():
    from_dt = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)
    to_dt = datetime(2026, 12, 19, 23, 59)  # naive

    f_norm, t_norm = _validate_date_range(from_dt, to_dt)
    assert f_norm.tzinfo == timezone.utc
    assert t_norm.tzinfo == timezone.utc
    assert f_norm < t_norm


def test_validate_date_range_rejects_inverted_dates():
    d1 = datetime(2026, 12, 20, tzinfo=timezone.utc)
    d2 = datetime(2026, 12, 18, tzinfo=timezone.utc)
    with pytest.raises(HTTPException) as exc:
        _validate_date_range(d1, d2)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_analytics_map_flags_missing_catalogues(monkeypatch):
    fake_db = FakeDB(
        weather=[
            {
                "region_key": "41.50_0.50",
                "temperature": 10.0,
                "weather_code": 61,
                "fetched_at": datetime(2026, 12, 19, tzinfo=timezone.utc),
            }
        ],
        movies=[],
        books=[],
    )
    monkeypatch.setattr("app.analytics.router.db", fake_db)

    res = await analytics_map(skip=0, limit=10)
    assert res["count"] == 1
    assert res["regions"][0]["mood"] == "acollidor"
    assert res["incomplete_data"] is True
    assert set(res["missing_sources"]) == {"movies", "books"}


@pytest.mark.asyncio
async def test_upcoming_holidays_attaches_themed_works(monkeypatch):
    fake_db = FakeDB(
        holidays=[
            {
                "country": "ES",
                "date": datetime(2026, 12, 25, tzinfo=timezone.utc),
                "name": "Christmas Day",
                "local_name": "Navidad",
                "regions": [],
            }
        ],
        movies=[{"tmdb_id": 771, "title": "Solo en casa", "genres": ["comedia", "familiar"], "themes": ["nadal"]}],
        books=[{"ol_key": "/works/OL32466W", "title": "A Christmas Carol", "genres": ["drama"], "themes": ["nadal"]}],
        collections=["holidays"],
    )
    monkeypatch.setattr("app.analytics.router.db", fake_db)

    res = await upcoming_holidays(country="es", region="es-ct")
    assert res["country"] == "ES"
    assert res["region"] == "ES-CT"
    assert res["incomplete_data"] is False
    assert res["holidays"][0]["theme"] == "nadal"
    assert len(res["holidays"][0]["themed_movies"]) == 1
    assert len(res["holidays"][0]["themed_books"]) == 1

@pytest.mark.asyncio
async def test_analytics_usage_computes_avg_ms(monkeypatch):
    fake_db = FakeDB(collections=["request_stats", "user_request_stats"])
    fake_db.etl_runs = FakeCollection([])
    fake_db.request_stats = FakeCollection(
        [{"method": "GET", "path": "/health", "count": 2, "errors": 0, "total_ms": 100.0}]
    )
    fake_db.user_request_stats = FakeCollection(
        [{"user_id": "u1", "count": 4, "errors": 1, "total_ms": 200.0}]
    )

    monkeypatch.setattr("app.analytics.router.db", fake_db)

    from app.analytics.router import analytics_usage

    res = await analytics_usage(limit=10, _admin={"role": "admin"})
    assert res["incomplete_data"] is False
    assert res["missing_sources"] == []
    assert res["request_stats"][0]["avg_ms"] == 50.0
    assert res["user_stats"][0]["avg_ms"] == 50.0