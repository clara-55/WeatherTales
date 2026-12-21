"""Builds the recommendations of one place. Used by the endpoint and by the precomputed map."""
from datetime import datetime, timedelta, timezone

from app.core.culture import kind_of_holiday
from app.core.genres import mood_for_weather
from app.core.places import nearest_place
from app.db.mongo import db
from app.recommendations.engine import active_factors, active_weights, has_enough_votes, item_id, rank

# Catalogue collection and ETL source of each kind of item
CATALOGUES = {
    "book": ("books", "open-library"),
    "movie": ("movies", "tmdb"),
}
EMPTY_TEXT = {"book": "llibres", "movie": "pel·lícules"}

# A holiday counts from a week before
HOLIDAY_WINDOW = timedelta(days=7)


async def upcoming_holiday(lat: float, lon: float) -> dict | None:
    """The first holiday from today to a week ahead where the user is, or None."""
    place = nearest_place(lat, lon)
    if place is None:
        return None
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    query = {
        "country": place.country,
        "regions": {"$in": [place.region, []]},  # the region's own ones and the national ones
        "date": {"$gte": today, "$lte": today + HOLIDAY_WINDOW},
    }
    return await db.holidays.find_one(query, {"_id": 0}, sort=[("date", 1)])


async def catalogue_updated_at(source: str):
    """When the catalogue was last refreshed: the end of its last ETL run that saved something."""
    run = await db.etl_runs.find_one(
        {"source": source, "saved": {"$gt": 0}}, sort=[("finished_at", -1)])
    return run["finished_at"] if run else None


async def load_catalogue(kinds: list[str], genre: str | None = None) -> dict[str, dict]:
    """Items of each kind (only of one genre if asked) and when they were last refreshed."""
    query = {"genres": genre} if genre else {}
    catalogue = {}
    for kind in kinds:
        collection, source = CATALOGUES[kind]
        catalogue[kind] = {
            "source": source,
            "items": await db[collection].find(query, {"_id": 0}).to_list(None),
            "updated_at": await catalogue_updated_at(source),
        }
    return catalogue


def recommend(weather: dict, holiday: dict | None, catalogue: dict[str, dict], limit: int,
              genre: str | None = None, taste: dict[str, float] | None = None,
              marked: dict[tuple[str, str], dict[str, str]] | None = None) -> dict:
    """The whole answer of /recommendations. It only computes: everything is already loaded."""
    marked = marked or {}
    mood = mood_for_weather(weather["weather_code"])
    theme = kind_of_holiday(holiday["name"]).theme if holiday else None

    results, notes = {}, []
    for kind, data in catalogue.items():
        items = [item for item in data["items"] if has_enough_votes(item, kind)]
        read = marked.get((kind, "read"), {})
        candidates = [item for item in items if item_id(item, kind) not in read]
        wanted = set(marked.get((kind, "want_to_read"), {}))
        # Rank everything once: the best ones, and apart the best ones about the holiday
        ranked = rank(candidates, kind, mood, len(candidates), genre, taste, wanted, holiday)
        results[f"{kind}s"] = ranked[:limit]
        if theme:
            results[f"holiday_{kind}s"] = [item for item in ranked if theme in item["themes"]][:limit]
        if not items:
            what = f"{EMPTY_TEXT[kind]} de {genre}" if genre else EMPTY_TEXT[kind]
            notes.append(f"Encara no tenim {what} al catàleg")
        elif not candidates:
            notes.append(f"Ja has marcat com a llegit o vist tot el que tenim: {EMPTY_TEXT[kind]}")

    if taste is None:
        notes.append("Encara no coneixem els teus gustos: no compten a la puntuació")
    return {
        "weather": {**weather, "mood": mood},
        "holiday": holiday,
        "weights": active_weights(active_factors(taste, holiday)),
        "catalogue_updated_at": {data["source"]: data["updated_at"] for data in catalogue.values()},
        "notes": notes,
        **results,
    }
