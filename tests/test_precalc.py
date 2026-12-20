"""The precomputed answer must be the same as the one computed on the spot."""
import asyncio
from datetime import datetime, timezone

from app.etl import jobs
from app.recommendations.precalc import PRECALC_LIMIT, cut_answer
from app.recommendations.service import recommend

NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)
WEATHER = {"region_key": "41.50_0.50", "temperature": 8.5, "weather_code": 61, "fetched_at": NOW}
CHRISTMAS = {"name": "Christmas Day", "local_name": "Navidad", "date": NOW}


def catalogue(*kinds):
    books = [{"ol_key": f"/works/{n}", "title": f"Book {n}", "genres": ["romantic"],
              "themes": ["nadal"] if n % 2 else [], "edition_count": n} for n in range(30)]
    movies = [{"tmdb_id": n, "title": f"Movie {n}", "genres": ["drama"], "popularity": n, "vote_count": 100}
              for n in range(30)]
    every = {
        "book": {"source": "open-library", "items": books, "updated_at": NOW},
        "movie": {"source": "tmdb", "items": movies, "updated_at": NOW},
    }
    return {kind: every[kind] for kind in kinds}


def test_cut_answer_equals_the_live_one():
    stored = recommend(WEATHER, CHRISTMAS, catalogue("book", "movie"), PRECALC_LIMIT)
    for kinds in (["book"], ["movie"], ["book", "movie"]):
        for limit in (1, 5, PRECALC_LIMIT):
            live = recommend(WEATHER, CHRISTMAS, catalogue(*kinds), limit)
            assert cut_answer(stored, WEATHER, kinds, limit) == live


def test_movies_with_few_votes_are_left_out():
    data = catalogue("movie")
    data["movie"]["items"] = [
        {"tmdb_id": 1, "title": "Unknown", "genres": ["drama"], "popularity": 900, "vote_count": 1},
        {"tmdb_id": 2, "title": "Known", "genres": ["drama"], "popularity": 10, "vote_count": 50},
    ]
    movies = recommend(WEATHER, None, data, 5)["movies"]
    assert [movie["title"] for movie in movies] == ["Known"]


def test_map_is_computed_even_when_the_etl_fails(monkeypatch):
    calls = []

    async def failed_etl(run_id):
        return {"run_id": run_id, "errors": ["Open-Meteo is down"]}

    async def fake_precompute():
        calls.append("map")

    monkeypatch.setattr(jobs, "precompute_map", fake_precompute)
    run = asyncio.run(jobs.then_map(failed_etl)("abc"))
    assert run["run_id"] == "abc" and calls == ["map"]
