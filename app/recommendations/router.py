from enum import Enum

from fastapi import APIRouter, HTTPException, Query

from app.clients.http import ExternalAPIError
from app.core.genres import Genre, mood_for_weather
from app.db.mongo import db
from app.etl.weather import get_weather
from app.recommendations.engine import active_weights, rank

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
):
    """Books and movies for the weather of a place, with the reason for each one.

    Everything is read from our database: the catalogues come from the ETLs and
    the weather from the regional cache. No external API is called for the catalogue.
    """
    try:
        weather = await get_weather(lat, lon)
    except ExternalAPIError:
        raise HTTPException(503, "Open-Meteo no respon i no tenim dades guardades d'aquesta zona")
    mood = mood_for_weather(weather["weather_code"])

    kinds = ["book", "movie"] if type == ItemType.ALL else [type.value]
    query = {"genres": genre.value} if genre else {}
    asked = genre.value if genre else None

    results, catalogues, notes = {}, {}, []
    for kind in kinds:
        collection, source = CATALOGUES[kind]
        items = await db[collection].find(query, {"_id": 0}).to_list(None)
        results[f"{kind}s"] = rank(items, kind, mood, limit, asked)
        catalogues[source] = await catalogue_updated_at(source)
        if not items:
            what = f"{EMPTY_TEXT[kind]} de {asked}" if asked else EMPTY_TEXT[kind]
            notes.append(f"Encara no tenim {what} al catàleg")

    notes.append("Encara no coneixem els teus gustos: v1 només fa servir el temps i la popularitat")
    return {
        "weather": {**weather, "mood": mood},
        "weights": active_weights(["weather", "popularity"]),
        "catalogue_updated_at": catalogues,
        "notes": notes,
        **results,
    }
