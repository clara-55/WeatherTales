import asyncio
import math

import pytest

from app.etl.books import clean_book, genres_from_subjects
from app.recommendations.engine import active_weights, popularity_score, rank, taste_score, weather_fit
from app.recommendations import router
from app.recommendations.router import add_feedback, user_tastes


def test_active_weights_share_the_missing_ones():
    weights = active_weights(["weather", "popularity"])
    assert weights == pytest.approx({"weather": 2 / 3, "popularity": 1 / 3})
    assert sum(weights.values()) == pytest.approx(1)


def test_weather_fit_uses_the_best_genre_of_the_mood():
    # acollidor (rain) -> romantic, misteri, drama
    assert weather_fit(["drama", "misteri"], "acollidor") == (0.8, "misteri")
    assert weather_fit(["comedia"], "acollidor") == (0.0, None)


def test_popularity_score_is_logarithmic_and_bounded():
    assert popularity_score(100, 100) == 1
    assert popularity_score(0, 100) == 0
    assert popularity_score(10, 100) == pytest.approx(math.log(11) / math.log(101))
    assert popularity_score(5, 0) == 0


def test_rank_puts_weather_fit_before_popularity():
    books = [
        {"ol_key": "/works/A", "title": "Popular comedy", "genres": ["comedia"], "edition_count": 5000},
        {"ol_key": "/works/B", "title": "Rainy romance", "genres": ["romantic"], "edition_count": 10},
    ]
    ranked = rank(books, "book", "acollidor", limit=2)
    assert [b["title"] for b in ranked] == ["Rainy romance", "Popular comedy"]
    assert "plou" in ranked[0]["why"][0]


def test_genres_from_subjects_keeps_the_asked_genre_and_finds_others():
    subjects = ["Fiction, fantasy, general", "Adventure stories"]
    assert genres_from_subjects(subjects, "misteri") == ["aventura", "fantasia", "misteri"]


def test_clean_book_keeps_only_what_we_need():
    work = {"key": "/works/OL1W", "title": "Alice", "author_name": ["Lewis Carroll"], "cover_i": 7,
            "subject": ["Fantasy"], "edition_count": 3549, "first_publish_year": 1865, "ia": "x"}
    book = clean_book(work, "fantasia")
    assert book["authors"] == ["Lewis Carroll"]
    assert book["cover_id"] == 7
    assert book["genres"] == ["fantasia"]
    assert "ia" not in book


def test_taste_score_is_the_mean_of_the_item_genres():
    taste = {"fantasia": 0.9, "misteri": 0.1}
    assert taste_score(["fantasia", "misteri"], taste) == pytest.approx(0.5)
    assert taste_score([], taste) == 0.5


def test_rank_uses_the_tastes_of_the_user():
    # Same weather fit (none) and same popularity: only the tastes can decide
    movies = [
        {"tmdb_id": 1, "title": "Horror", "genres": ["terror"], "popularity": 10},
        {"tmdb_id": 2, "title": "Comedy", "genres": ["comedia"], "popularity": 10},
    ]
    taste = {"terror": 0.2, "comedia": 0.9}
    ranked = rank(movies, "movie", "acollidor", limit=2, taste=taste, wanted={"2"})
    assert [m["title"] for m in ranked] == ["Comedy", "Horror"]
    assert "t'agrada: comedia" in ranked[0]["why"]
    assert "és a la teva llista de pendents" in ranked[0]["why"]


def test_add_feedback_says_what_the_user_marked_in_each_item():
    # A book and a movie can share an id: the type tells them apart. TMDB ids are numbers, ours are text
    answer = {"books": [{"type": "book", "id": "7"}], "movies": [{"type": "movie", "id": 7}, {"type": "movie", "id": 8}]}
    marked = {("movie", "like"): {"7": "a"}, ("movie", "want_to_read"): {"7": "b"}, ("book", "read"): {"9": "c"}}
    add_feedback(answer, marked)
    assert answer["books"][0]["feedback"] == {}
    assert [item["feedback"] for item in answer["movies"]] == [{"like": "a", "want_to_read": "b"}, {}]


class FakeFeedback:
    """db.user_feedback with no feedback at all."""
    def find(self, query):
        return self

    async def to_list(self, length):
        return []


def test_user_tastes_follow_the_genres_just_chosen(monkeypatch):
    # The saved taste_profile is from before: it must not hide the genres the user has just chosen in the profile
    monkeypatch.setattr(router, "db", type("FakeDb", (), {"user_feedback": FakeFeedback()})())
    user = {"_id": "u1", "preferences": {"genres": ["terror", "misteri", "drama"]}, "taste_profile": {"comedia": 1.0}}
    taste, marked = asyncio.run(user_tastes(user))
    assert marked == {}
    assert taste["terror"] > taste["comedia"]
