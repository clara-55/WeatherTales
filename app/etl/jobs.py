from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.etl.movies import run_movies_etl
from app.etl.weather import run_weather_etl

#Source name in the URL -> ETL function
ETL_JOBS = {
    "tmdb": run_movies_etl,
    "open-meteo": run_weather_etl,
}

scheduler = AsyncIOScheduler(timezone="UTC")

def start_scheduler() -> None:
    """Run every ETL peridically in the background"""
    # Weather changes fast: every 30 min, and once right at startup
    scheduler.add_job(run_weather_etl, "interval", minutes=30, id="open-meteo", next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    
    #The movie catalogue changes slowly: once a day
    scheduler.add_job(run_movies_etl, "interval", hours=24, id="tmdb", max_instances=1, coalesce=True)
    
    scheduler.start()