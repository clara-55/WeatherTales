"""Recommendations of every city of the map, computed in the background after each ETL.

They are the same for everyone without login, so computing them once per refresh
saves reading and ranking the whole catalogue on every request.
"""
import asyncio
from datetime import datetime, timezone

from app.core.places import PLACES
from app.db.mongo import db
from app.etl.weather import region_key
from app.recommendations.service import CATALOGUES, load_catalogue, recommend, upcoming_holiday

# As many items as /recommendations can ever be asked for (its maximum `limit`)
PRECALC_LIMIT = 20

# Two ETLs can end at once: one map at a time, so the last one always has the newest data
map_lock = asyncio.Lock()


async def precompute_map() -> int:
    """Compute and store the recommendations of every city with known weather. Returns how many."""
    async with map_lock:
        catalogue = await load_catalogue(["book", "movie"])  # read once, used for every city
        done = 0
        for place in PLACES:
            key = region_key(place.lat, place.lon)
            weather = await db.weather_cache.find_one({"region_key": key}, {"_id": 0})
            if weather is None:
                continue  # the weather ETL has never worked for this city
            holiday = await upcoming_holiday(place.lat, place.lon)
            doc = {
                "region_key": key,
                "city": place.name,
                "country": place.country,
                "lat": place.lat,
                "lon": place.lon,
                "weather_fetched_at": weather["fetched_at"],
                "computed_at": datetime.now(timezone.utc),
                "answer": recommend(weather, holiday, catalogue, PRECALC_LIMIT),
            }
            await db.recommendations_precalc.replace_one({"region_key": key}, doc, upsert=True)
            done += 1
        return done


async def find_precomputed(weather: dict, kinds: list[str], limit: int) -> dict | None:
    """The stored answer for this cell, cut to what was asked, or None if it does not apply.

    It must come from the very same weather reading: with a newer one it would be out of date.
    """
    doc = await db.recommendations_precalc.find_one({
        "region_key": weather["region_key"],
        "weather_fetched_at": weather["fetched_at"],
    })
    if doc is None:
        return None
    return cut_answer(doc["answer"], weather, kinds, limit)


def cut_answer(stored: dict, weather: dict, kinds: list[str], limit: int) -> dict:
    """Keep only the asked kinds and number of items, with the current age of the weather."""
    sources = [CATALOGUES[kind][1] for kind in kinds]
    answer = {
        "weather": {**weather, "mood": stored["weather"]["mood"]},
        "holiday": stored["holiday"],
        "weights": stored["weights"],
        "catalogue_updated_at": {s: stored["catalogue_updated_at"][s] for s in sources},
        "notes": stored["notes"],
    }
    for kind in kinds:
        for name in (f"{kind}s", f"holiday_{kind}s"):
            if name in stored:
                answer[name] = stored[name][:limit]
    return answer
