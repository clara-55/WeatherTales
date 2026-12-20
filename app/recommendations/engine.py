"""Recommendation engine: weather + popularity + the user's tastes.

score = w1·weather + w2·culture + w3·popularity + w4·taste

Some factors to explain: culture needs a holiday close in time, and taste needs a
user we know something about. Their weights are not lost: they are shared among the
factors we do have, so the score stays between 0 and 1.
"""
import math

from app.core.culture import HolidayKind, kind_of_holiday
from app.core.genres import MOOD_GENRES, Genre

WEIGHTS = {"weather": 0.4, "culture": 0.2, "popularity": 0.2, "taste": 0.2}

# Moods and holidays list their genres from best to worst fit: the first one fits best
GENRE_FIT = [1.0, 0.8, 0.6]

# A work that only shares a genre with the holiday is worth half of one about the holiday itself
HOLIDAY_GENRE_FACTOR = 0.5

# Preference of a genre the user never chose nor reacted to
UNKNOWN_TASTE = 0.25

# Short words for the "why" of each recommendation
MOOD_TEXT = {
    "energic": "fa sol",
    "reflexiu": "està ennuvolat",
    "intrigant": "hi ha boira",
    "acollidor": "plou",
    "magic": "neva",
    "intens": "hi ha tempesta",
}

# Where the pictures of each catalogue live: we store only the id, the image stays on their servers
TMDB_POSTER_URL = "https://image.tmdb.org/t/p/w342{}"
OPENLIBRARY_COVER_URL = "https://covers.openlibrary.org/b/id/{}-M.jpg"

# Field that measures popularity in each catalogue
POPULARITY_FIELD = {"movie": "popularity", "book": "edition_count"}

# TMDB's popularity ignores the votes: a movie nobody has rated yet can be near the top
MIN_VOTES = 50


def active_factors(taste: dict[str, float] | None, holiday: dict | None = None) -> list[str]:
    """Factors we can compute for this request."""
    return (["weather", "popularity"]
            + (["culture"] if holiday else [])
            + (["taste"] if taste else []))

def active_weights(factors: list[str]) -> dict[str, float]:
    """Weights of the factors we can compute, scaled up so they add up to 1."""
    total = sum(WEIGHTS[f] for f in factors)
    return {f: WEIGHTS[f] / total for f in factors}


def genre_fit(item_genres: list[str], genres: list[Genre]) -> tuple[float, str | None]:
    """How well an item fits an ordered list of genres (0-1) and the genre that gave that fit."""
    best, best_genre = 0.0, None
    for position, genre in enumerate(genres):
        if genre.value in item_genres and GENRE_FIT[position] > best:
            best, best_genre = GENRE_FIT[position], genre.value
    return best, best_genre


def weather_fit(item_genres: list[str], mood: str) -> tuple[float, str | None]:
    """How well an item fits the weather (0-1) and the genre that gave that fit."""
    return genre_fit(item_genres, MOOD_GENRES[mood])


def culture_fit(item: dict, kind: HolidayKind) -> tuple[float, str | None]:
    """How well an item fits a holiday (0-1) and the reason."""
    if kind.theme and kind.theme in item.get("themes", []):
        return 1.0, f"és de temàtica {kind.theme}"
    fit, genre = genre_fit(item.get("genres", []), kind.genres)
    return fit * HOLIDAY_GENRE_FACTOR, f"el gènere {genre} hi encaixa" if genre else None

def popularity_score(value: float, max_value: float) -> float:
    """Popularity between 0 and 1, on a log scale.

    The log stops a few blockbusters (popularity 5000) from flattening
    everything else (popularity 50) to almost zero.
    """
    if max_value <= 0:
        return 0.0
    return math.log1p(value) / math.log1p(max_value)


def taste_score(item_genres: list[str], taste: dict[str, float]) -> float:
    """Mean preference of the item's genres (0-1). 0.5 is neutral: nothing known."""
    if not item_genres:
        return 0.5
    return sum(taste.get(genre, 0.5) for genre in item_genres) / len(item_genres)


def item_id(item: dict, kind: str) -> str:
    """Id as text, the way user_feedback stores it (TMDB ids are numbers in our catalogue)."""
    return str(item["ol_key"] if kind == "book" else item["tmdb_id"])


def has_enough_votes(item: dict, kind: str) -> bool:
    """Whether enough people have rated a movie to recommend it. Books have no votes, so they always pass."""
    return kind != "movie" or item.get("vote_count", 0) >= MIN_VOTES


def rank(items: list[dict], kind: str, mood: str, limit: int, asked_genre: str | None = None,
         taste: dict[str, float] | None = None, wanted: set[str] = frozenset(),
         holiday: dict | None = None) -> list[dict]:
    """Score every candidate and return the best ones with the reasons behind each score.
    taste = the user's preference per genre; wanted = ids in their want-to-read list;
    holiday = the one that is today or close, as stored in the database.
    """
    weights = active_weights(active_factors(taste, holiday))
    field = POPULARITY_FIELD[kind]
    max_popularity = max((item.get(field, 0) for item in items), default=0)
    holiday_kind = kind_of_holiday(holiday["name"]) if holiday else None

    scored = []
    for item in items:
        fit, fit_genre = weather_fit(item.get("genres", []), mood)
        popularity = popularity_score(item.get(field, 0), max_popularity)
        score = weights["weather"] * fit + weights["popularity"] * popularity
        if taste:
            score += weights["taste"] * taste_score(item.get("genres", []), taste)

        why = []
        if asked_genre:
            why.append(f"has demanat {asked_genre}")
        if fit_genre:
            why.append(f"{MOOD_TEXT[mood]}: el gènere {fit_genre} hi encaixa")
        if holiday:
            culture, reason = culture_fit(item, holiday_kind)
            score += weights["culture"] * culture
            if reason:
                why.append(f"festiu proper ({holiday['local_name']}): {reason}")
        if taste:
            liked = [genre for genre in item.get("genres", []) if taste.get(genre, 0) > UNKNOWN_TASTE]
            if liked:
                why.append(f"t'agrada: {', '.join(liked)}")
        if item_id(item, kind) in wanted:
            why.append("és a la teva llista de pendents")
        why.append(popularity_reason(item, kind))
        scored.append({**public_fields(item, kind), "score": round(score, 3), "why": why})

    scored.sort(key=lambda entry: entry["score"], reverse=True)
    return scored[:limit]


def popularity_reason(item: dict, kind: str) -> str:
    if kind == "book":
        return f"popular: {item.get('edition_count', 0)} edicions"
    return f"popular a TMDB: nota {item.get('vote_average', 0)} amb {item.get('vote_count', 0)} vots"


def public_fields(item: dict, kind: str) -> dict:
    """What the client sees of each item."""
    if kind == "book":
        return {
            "type": "book",
            "id": item["ol_key"],
            "title": item["title"],
            "authors": item.get("authors", []),
            "year": item.get("first_publish_year"),
            "genres": item.get("genres", []),
            "themes": item.get("themes", []),
            "image": OPENLIBRARY_COVER_URL.format(item["cover_id"]) if item.get("cover_id") else None,
        }
    return {
        "type": "movie",
        "id": item["tmdb_id"],
        "title": item["title"],
        "release_date": item.get("release_date"),
        "genres": item.get("genres", []),
        "themes": item.get("themes", []),
        "rating": item.get("vote_average"),
        "image": TMDB_POSTER_URL.format(item["poster_path"]) if item.get("poster_path") else None,
    }
