from fastapi import APIRouter, HTTPException, Query

from app.clients.http import ExternalAPIError
from app.etl.weather import get_weather

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get("")
async def current_weather(
    lat: float = Query(ge=-90, le=90, description="Latitude"),
    lon: float = Query(ge=-180, le=180, description="Longitude"),
):
    """Current weather of the region that contains the point, served from the cache when fresh."""
    try:
        return await get_weather(lat, lon)
    except ExternalAPIError:
        raise HTTPException(503, "Open-Meteo no respon i no tenim dades guardades d'aquesta zona")
