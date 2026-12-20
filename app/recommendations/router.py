from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials

from app.auth.dependencies import bearer, get_current_user
from app.clients.http import ExternalAPIError
from app.core.genres import Genre
from app.db.mongo import db
from app.etl.weather import get_weather
from app.me.router import compute_taste_profile
from app.recommendations.precalc import find_precomputed
from app.recommendations.service import load_catalogue, recommend, upcoming_holiday

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


class ItemType(str, Enum):
    BOOK = "book"
    MOVIE = "movie"
    ALL = "all"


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
    kinds = ["book", "movie"] if type == ItemType.ALL else [type.value]

    # Without login or genre the answer is the same for everyone: use the precomputed one if we have it
    if user is None and genre is None:
        answer = await find_precomputed(weather, kinds, limit)
        if answer:
            return answer

    asked = genre.value if genre else None
    taste, marked = await user_tastes(user)
    holiday = await upcoming_holiday(lat, lon)
    catalogue = await load_catalogue(kinds, asked)
    return recommend(weather, holiday, catalogue, limit, asked, taste, marked)
