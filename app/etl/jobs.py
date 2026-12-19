from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.etl.books import run_books_etl
from app.etl.movies import run_movies_etl
from app.etl.weather import WEATHER_TTL, run_weather_etl
from app.etl.holidays import run_holidays_etl

# Source name in the URL -> ETL function
ETL_JOBS = {
    "open-meteo": run_weather_etl,
    "tmdb": run_movies_etl,
    "open-library": run_books_etl,
    "nager-date": run_holidays_etl,
}

# How often each source is refreshed. /health also uses it to spot stale data.
ETL_INTERVALS = {
    "open-meteo": WEATHER_TTL,
    "tmdb": timedelta(hours=24),
    "open-library": timedelta(hours=24),  # catalogues change little
    "nager-date": timedelta(days=30),  # holidays change yearly
}

# Sources refreshed once right at startup, so there is fresh data from the first minute
RUN_AT_STARTUP = {"open-meteo", "nager-date"}  # weather and holidays are time-sensitive, the catalogues are not

scheduler = AsyncIOScheduler(timezone="UTC")


def start_scheduler() -> None:
    """Run every ETL periodically in the background."""
    now = datetime.now(timezone.utc)
    for source, job in ETL_JOBS.items():
        # Only pass next_run_time when we want a run now: passing None would add the job paused
        extra = {"next_run_time": now} if source in RUN_AT_STARTUP else {}
        scheduler.add_job(
            job,
            "interval",
            seconds=ETL_INTERVALS[source].total_seconds(),
            id=source,
            max_instances=1,  # never two runs of the same ETL at once
            coalesce=True,    # if several runs were missed, do only one
            **extra,
        )
    scheduler.start()
