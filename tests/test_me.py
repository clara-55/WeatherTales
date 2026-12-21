import asyncio
from datetime import datetime, timezone

from app.me import router
from app.me.router import get_insights, get_library


class FakeCursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, *_args):
        return self

    async def to_list(self, _length):
        return list(self.docs)


class FakeCollection:
    """Keeps the documents and answers find() with an exact match or $in on each field."""
    def __init__(self, docs):
        self.docs = docs

    def find(self, query, _projection=None):
        def matches(doc):
            for field, wanted in query.items():
                value = doc.get(field)
                if isinstance(wanted, dict) and "$in" in wanted:
                    if value not in wanted["$in"]:
                        return False
                elif value != wanted:
                    return False
            return True
        return FakeCursor([d for d in self.docs if matches(d)])


def fake_db(feedback, books=(), movies=()):
    return type("FakeDb", (), {
        "user_feedback": FakeCollection(list(feedback)),
        "books": FakeCollection(list(books)),
        "movies": FakeCollection(list(movies)),
    })()


USER = {"_id": "u1", "preferences": {"genres": ["terror", "misteri", "drama"]}, "taste_profile": {"comedia": 1.0}}
NOW = datetime(2026, 12, 21, tzinfo=timezone.utc)


def mark(item_id, item_type, action="want_to_read", genres=()):
    return {"_id": f"f-{item_id}", "user_id": "u1", "item_id": item_id, "item_type": item_type,
            "action": action, "genres": list(genres), "created_at": NOW}


def test_library_brings_the_title_of_each_item_from_the_catalogue(monkeypatch):
    monkeypatch.setattr(router, "db", fake_db(
        [mark("/works/OL1W", "book"), mark("27205", "movie"), mark("/works/GONE", "book")],
        books=[{"ol_key": "/works/OL1W", "title": "Rebecca", "authors": ["Daphne du Maurier"],
                "first_publish_year": 1938, "cover_id": 12}],
        # TMDB ids are numbers in the catalogue and text in user_feedback
        movies=[{"tmdb_id": 27205, "title": "Inception", "release_date": "2010-07-15"}],
    ))
    answer = asyncio.run(get_library(status="want_to_read", user=USER))
    works = {item["item_id"]: item["work"] for item in answer["items"]}
    assert works["/works/OL1W"]["title"] == "Rebecca"
    assert works["/works/OL1W"]["authors"] == ["Daphne du Maurier"]
    assert works["/works/OL1W"]["image"].endswith("/12-M.jpg")
    assert works["27205"]["title"] == "Inception"
    assert works["/works/GONE"] is None  # no longer in the catalogue: the web shows a link instead


def test_insights_follow_the_genres_just_chosen(monkeypatch):
    # The saved taste_profile is from before the user changed their genres: it must not be shown
    monkeypatch.setattr(router, "db", fake_db([mark("/works/OL1W", "book", "like", ["terror"])]))
    answer = asyncio.run(get_insights(user=USER))
    assert answer["taste_profile"]["terror"] > answer["taste_profile"]["comedia"]
    assert answer["top_genres"][0]["genre"] == "terror"
    assert answer["counts"]["like"] == 1
