import asyncio

import pytest

from app.core.culture import OTHER_HOLIDAY, kind_of_holiday
from app.core.places import nearest_place
from app.etl import movies
from app.etl.books import is_about
from app.recommendations.engine import active_weights, rank

CHRISTMAS = {"name": "Christmas Day", "local_name": "Navidad"}


@pytest.mark.parametrize("name, theme", [
    ("Christmas Day", "nadal"),
    ("St. Stephen's Day", "nadal"),
    ("All Saints Day", "halloween"),
    ("National Day of Catalonia", None),
])
def test_theme_of_a_holiday(name, theme):
    assert kind_of_holiday(name).theme == theme


def test_unknown_holiday_uses_the_default_genres():
    assert kind_of_holiday("Mountain Day") is OTHER_HOLIDAY


def test_nearest_place():
    assert nearest_place(41.60, 0.65).name == "Lleida"
    assert nearest_place(0, -30) is None  # middle of the Atlantic


def test_a_book_is_about_christmas_only_if_its_title_says_so():
    assert is_about({"title": "A Christmas Carol"}, ("christmas",))
    assert not is_about({"title": "The Hound of the Baskervilles"}, ("christmas",))


def test_weights_with_a_holiday_add_up_to_one():
    weights = active_weights(["weather", "popularity", "culture"])
    assert weights == pytest.approx({"weather": 0.5, "popularity": 0.25, "culture": 0.25})


def test_a_christmas_movie_beats_one_that_only_shares_the_genre():
    items = [
        {"tmdb_id": 1, "title": "Family", "genres": ["familiar"], "popularity": 10},
        {"tmdb_id": 2, "title": "Christmas", "genres": ["familiar"], "popularity": 10, "themes": ["nadal"]},
    ]
    ranked = rank(items, "movie", "reflexiu", limit=2, holiday=CHRISTMAS)
    assert [m["title"] for m in ranked] == ["Christmas", "Family"]
    assert "festiu proper (Navidad): és de temàtica nadal" in ranked[0]["why"]


def test_movies_etl_with_a_fake_api(monkeypatch):
    """The whole ETL without network or database: only Christmas searches give the Christmas theme."""
    saved = []

    async def fake_get_json(url, params=None, headers=None):
        return {"results": [{"id": params.get("with_keywords", 1), "title": "X", "genre_ids": [35]}]}

    async def fake_save_movie(movie, theme=None):
        saved.append((movie["tmdb_id"], theme))
        return True

    async def fake_save_run(source, started_at, read, saved, errors, run_id=None, inserted=None):
        return {"read": read, "saved": saved, "errors": errors}

    monkeypatch.setattr(movies, "get_json", fake_get_json)
    monkeypatch.setattr(movies, "save_movie", fake_save_movie)
    monkeypatch.setattr(movies, "save_run", fake_save_run)

    run = asyncio.run(movies.run_movies_etl())
    assert run["errors"] == []
    assert run["read"] == run["saved"] == len(saved)
    assert (207317, "nadal") in saved
    assert (1, None) in saved
