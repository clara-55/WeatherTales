"""Recommendation engine, v1: weather + popularity.

score = w1·weather + w2·culture + w3·popularity + w4·taste

v1 has no culture (holidays) and no user tastes yet. Their weights are not lost:
they are shared among the factors we do have, so the score stays between 0 and 1.
"""
import math

from app.core.genres import MOOD_GENRES

WEIGHTS = {"weather": 0.4, "culture": 0.2, "popularity": 0.2, "taste": 0.2}

# A mood lists its genres from best to worst fit: the first one fits best
MOOD_FIT = [1.0, 0.8, 0.6]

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


def active_weights(factors: list[str]) -> dict[str, float]:
    """Weights of the factors we can compute, scaled up so they add up to 1."""
    total = sum(WEIGHTS[f] for f in factors)
    return {f: WEIGHTS[f] / total for f in factors}


def weather_fit(item_genres: list[str], mood: str) -> tuple[float, str | None]:
    """How well an item fits the weather (0-1) and the genre that gave that fit."""
    best, best_genre = 0.0, None
    for position, genre in enumerate(MOOD_GENRES[mood]):
        if genre.value in item_genres and MOOD_FIT[position] > best:
            best, best_genre = MOOD_FIT[position], genre.value
    return best, best_genre


def popularity_score(value: float, max_value: float) -> float:
    """Popularity between 0 and 1, on a log scale.

    The log stops a few blockbusters (popularity 5000) from flattening
    everything else (popularity 50) to almost zero.
    """
    if max_value <= 0:
        return 0.0
    return math.log1p(value) / math.log1p(max_value)


def rank(items: list[dict], kind: str, mood: str, limit: int, asked_genre: str | None = None) -> list[dict]:
    """Score every candidate and return the best ones with the reasons behind each score."""
    weights = active_weights(["weather", "popularity"])
    field = POPULARITY_FIELD[kind]
    max_popularity = max((item.get(field, 0) for item in items), default=0)

    scored = []
    for item in items:
        fit, fit_genre = weather_fit(item.get("genres", []), mood)
        popularity = popularity_score(item.get(field, 0), max_popularity)
        score = weights["weather"] * fit + weights["popularity"] * popularity

        why = []
        if asked_genre:
            why.append(f"has demanat {asked_genre}")
        if fit_genre:
            why.append(f"{MOOD_TEXT[mood]}: el gènere {fit_genre} hi encaixa")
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
            "image": OPENLIBRARY_COVER_URL.format(item["cover_id"]) if item.get("cover_id") else None,
        }
    return {
        "type": "movie",
        "id": item["tmdb_id"],
        "title": item["title"],
        "release_date": item.get("release_date"),
        "genres": item.get("genres", []),
        "rating": item.get("vote_average"),
        "image": TMDB_POSTER_URL.format(item["poster_path"]) if item.get("poster_path") else None,
    }
