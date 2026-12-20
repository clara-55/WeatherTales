from datetime import datetime, timedelta, timezone
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import bearer, get_current_user
from app.clients.http import ExternalAPIError
from app.core.culture import kind_of_holiday
from app.core.genres import Genre, mood_for_weather
from app.core.places import nearest_place
from app.db.mongo import db
from app.etl.weather import get_weather
from app.me.router import compute_taste_profile
from app.recommendations.engine import active_factors, active_weights, item_id, rank

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


class ItemType(str, Enum):
    BOOK = "book"
    MOVIE = "movie"
    ALL = "all"


# Catalogue collection and ETL source of each kind of item
CATALOGUES = {
    "book": ("books", "open-library"),
    "movie": ("movies", "tmdb"),
}
EMPTY_TEXT = {"book": "llibres", "movie": "pel·lícules"}


# A holiday counts from a week before
HOLIDAY_WINDOW = timedelta(days=7)


async def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict | None:
    """The logged-in user, or None without a token. A bad or expired token is still a 401."""
    return await get_current_user(creds) if creds else None


async def user_tastes(user: dict | None) -> tuple[dict | None, dict[tuple[str, str], set[str]]]:
    """Taste profile of the user (None when we know nothing) and their items by (type, action)."""
    if user is None:
        return None, {}
    docs = await db.user_feedback.find({"user_id": str(user["_id"])}).to_list(None)
    marked = {}
    for doc in docs:
        marked.setdefault((doc["item_type"], doc["action"]), set()).add(doc["item_id"])

    chosen = user.get("preferences", {}).get("genres", [])
    if not docs and not chosen:
        return None, marked
    # taste_profile is saved on each feedback: someone who only chose genres at sign-up has none yet
    return user.get("taste_profile") or compute_taste_profile(chosen, docs), marked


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


@router.get("")
async def recommendations(
    lat: float = Query(ge=-90, le=90, description="Latitude"),
    lon: float = Query(ge=-180, le=180, description="Longitude"),
    type: ItemType = Query(ItemType.ALL, description="book, movie or all"),
    genre: Genre | None = Query(None, description="Only items of this genre"),
    limit: int = Query(5, ge=1, le=20, description="Items per type"),
    user: dict | None = Depends(get_optional_user),
):
    """Books and movies for the weather of a place, with the reason for each one.

    Everything is read from our database: the catalogues come from the ETLs and
    the weather from the regional cache. No external API is called for the catalogue.
    Login is optional: with it, the user's tastes count and what they have read is left out.
    """
    try:
        weather = await get_weather(lat, lon)
    except ExternalAPIError:
        raise HTTPException(503, "Open-Meteo no respon i no tenim dades guardades d'aquesta zona")
    mood = mood_for_weather(weather["weather_code"])

    kinds = ["book", "movie"] if type == ItemType.ALL else [type.value]
    query = {"genres": genre.value} if genre else {}
    asked = genre.value if genre else None

    taste, marked = await user_tastes(user)
    holiday = await upcoming_holiday(lat, lon)
    theme = kind_of_holiday(holiday["name"]).theme if holiday else None

    results, catalogues, notes = {}, {}, []
    for kind in kinds:
        collection, source = CATALOGUES[kind]
        items = await db[collection].find(query, {"_id": 0}).to_list(None)
        read = marked.get((kind, "read"), set())
        candidates = [item for item in items if item_id(item, kind) not in read]
        wanted = marked.get((kind, "want_to_read"), set())
        # Rank everything once: the best ones, and apart the best ones about the holiday
        ranked = rank(candidates, kind, mood, len(candidates), asked, taste, wanted, holiday)
        results[f"{kind}s"] = ranked[:limit]
        if theme:
            results[f"holiday_{kind}s"] = [item for item in ranked if theme in item["themes"]][:limit]
        catalogues[source] = await catalogue_updated_at(source)
        if not items:
            what = f"{EMPTY_TEXT[kind]} de {asked}" if asked else EMPTY_TEXT[kind]
            notes.append(f"Encara no tenim {what} al catàleg")
        elif not candidates:
            notes.append(f"Ja has marcat com a llegit o vist tot el que tenim: {EMPTY_TEXT[kind]}")

    if taste is None:
        notes.append("Encara no coneixem els teus gustos: no compten a la puntuació")
    return {
        "weather": {**weather, "mood": mood},
        "holiday": holiday,
        "weights": active_weights(active_factors(taste, holiday)),
        "catalogue_updated_at": catalogues,
        "notes": notes,
        **results,
    }
