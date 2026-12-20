from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.dependencies import require_admin
from app.core.culture import kind_of_holiday
from app.core.genres import MOOD_GENRES, WEATHER_MOODS, mood_for_weather
from app.db.mongo import db

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_date_range(
    from_dt: datetime | None, to_dt: datetime | None
) -> tuple[datetime | None, datetime | None]:
    from_norm = _normalize_dt(from_dt)
    to_norm = _normalize_dt(to_dt)
    if from_norm and to_norm and from_norm > to_norm:
        raise HTTPException(400, "'from' no pot ser posterior a 'to'")
    return from_norm, to_norm


@router.get(
    "/map",
    summary="Current map with precomputed recommendations",
    description=(
        "Returns the current weather for each region from weather_cache "
        "combined with the precomputed best movie, book, and holiday from recommendations_precalc. "
        "Sets incomplete_data to true if any source is missing."
    ),
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "count": 1,
                        "skip": 0,
                        "limit": 50,
                        "regions": [
                            {
                                "region_key": "41.50_0.50",
                                "city": "Lleida",
                                "country": "ES",
                                "temperature": 12.7,
                                "weather_code": 3,
                                "mood": "reflexiu",
                                "suggested_genres": ["drama", "historic", "ciencia_ficcio"],
                            }
                        ],
                        "catalogue_totals": {"movies": 480, "books": 560},
                        "incomplete_data": False,
                        "missing_sources": [],
                    }
                }
            }
        }
    },
)
async def analytics_map(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """Resum per regió a partir de weather_cache (i precàlcul si existeix)."""
    docs = (
        await db.weather_cache.find({}, {"_id": 0})
        .sort("fetched_at", -1)
        .skip(skip)
        .limit(limit)
        .to_list(None)
    )
    precalc = {
        doc["region_key"]: doc
        for doc in await db.recommendations_precalc.find(
            {"region_key": {"$in": [doc["region_key"] for doc in docs]}},
            {
                "_id": 0,
                "region_key": 1,
                "city": 1,
                "country": 1,
                "lat": 1,
                "lon": 1,
                "computed_at": 1,
                "answer.holiday": 1,
                "answer.books": {"$slice": 1},
                "answer.movies": {"$slice": 1},
            },
        ).to_list(None)
    }
    movie_count = await db.movies.count_documents({})
    book_count = await db.books.count_documents({})

    regions = []
    for doc in docs:
        code = doc.get("weather_code", 0)
        mood = mood_for_weather(code)
        city = precalc.get(doc.get("region_key"), {})
        answer = city.get("answer", {})
        regions.append(
            {
                "region_key": doc.get("region_key"),
                "city": city.get("city"),
                "country": city.get("country"),
                "lat": city.get("lat"),
                "lon": city.get("lon"),
                "holiday": answer.get("holiday"),
                "book": next(iter(answer.get("books", [])), None),
                "movie": next(iter(answer.get("movies", [])), None),
                "computed_at": city.get("computed_at"),
                "temperature": doc.get("temperature"),
                "weather_code": code,
                "mood": mood,
                "suggested_genres": [g.value for g in MOOD_GENRES[mood]],
                "fetched_at": doc.get("fetched_at"),
            }
        )

    missing_sources = []
    if not regions:
        missing_sources.append("weather_cache")
    if movie_count == 0:
        missing_sources.append("movies")
    if book_count == 0:
        missing_sources.append("books")

    return {
        "count": len(regions),
        "skip": skip,
        "limit": limit,
        "regions": regions,
        "catalogue_totals": {"movies": movie_count, "books": book_count},
        "incomplete_data": bool(missing_sources),
        "missing_sources": missing_sources,
    }


@router.get(
    "/genre-by-weather",
    summary="Genres by weather mood",
    description=(
        "Aggregates historical weather readings from weather_obs within the from/to date range "
        "(filtered by observed_at normalized to UTC) and crosses them with movies and books. "
        "Metrics: observed_regions (reading count per mood), "
        "matching_movies, and matching_books (catalogue works matching those genres)."
    ),
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "from": "2026-12-19T00:00:00+00:00",
                        "to": "2026-12-20T23:59:59+00:00",
                        "items": [
                            {
                                "mood": "energic",
                                "observed_regions": 56,
                                "genres": ["aventura", "comedia", "familiar"],
                                "matching_movies": 184,
                                "matching_books": 307,
                            }
                        ],
                        "incomplete_data": False,
                        "notes": [],
                    }
                }
            }
        }
    },
)
async def genre_by_weather(
    from_dt: datetime | None = Query(None, alias="from", examples=["2026-12-19T00:00:00Z"]),
    to_dt: datetime | None = Query(None, alias="to", examples=["2026-12-20T23:59:59"]),
):
    """Creua estats d'ànim de l'històric (weather_obs) amb gèneres i recompte de catàleg."""
    from_dt, to_dt = _validate_date_range(from_dt, to_dt)

    date_filter = {}
    if from_dt or to_dt:
        date_filter["observed_at"] = {}
        if from_dt:
            date_filter["observed_at"]["$gte"] = from_dt
        if to_dt:
            date_filter["observed_at"]["$lte"] = to_dt

    weather_docs = await db.weather_obs.find(date_filter, {"_id": 0}).to_list(None)
    mood_counts = {mood: 0 for mood in WEATHER_MOODS}
    for doc in weather_docs:
        mood = mood_for_weather(doc.get("weather_code", 0))
        mood_counts[mood] = mood_counts.get(mood, 0) + 1

    movies = await db.movies.find({}, {"_id": 0, "genres": 1}).to_list(None)
    books = await db.books.find({}, {"_id": 0, "genres": 1}).to_list(None)

    breakdown = []
    for mood, genres in MOOD_GENRES.items():
        genre_names = [g.value for g in genres]
        matching_movies = sum(
            1 for m in movies if any(g in m.get("genres", []) for g in genre_names)
        )
        matching_books = sum(
            1 for b in books if any(g in b.get("genres", []) for g in genre_names)
        )
        breakdown.append(
            {
                "mood": mood,
                "observed_regions": mood_counts.get(mood, 0),
                "genres": genre_names,
                "matching_movies": matching_movies,
                "matching_books": matching_books,
            }
        )

    return {
        "from": from_dt,
        "to": to_dt,
        "items": breakdown,
        "incomplete_data": len(weather_docs) == 0,
        "notes": (
            ["Sense lectures meteorològiques en el rang demanat"]
            if not weather_docs
            else []
        ),
    }


@router.get(
    "/holidays/upcoming",
    summary="Upcoming holidays with themed works",
    description=(
        "Lists holidays starting from 00:00 UTC today for the given country "
        "and optional region (including national holidays with empty regions). "
        "Attaches suggested_genres, theme, and up to 5 themed_movies and themed_books."
    ),
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "country": "ES",
                        "region": "ES-CT",
                        "holidays": [
                            {
                                "country": "ES",
                                "date": "2026-12-25T00:00:00+00:00",
                                "name": "Christmas Day",
                                "local_name": "Navidad",
                                "regions": [],
                                "suggested_genres": ["familiar", "fantasia", "comedia"],
                                "theme": "nadal",
                                "themed_movies": [{"tmdb_id": 771, "title": "Solo en casa"}],
                                "themed_books": [{"ol_key": "/works/OL32466W", "title": "A Christmas Carol"}],
                            }
                        ],
                        "incomplete_data": False,
                        "missing_sources": [],
                    }
                }
            }
        }
    },
)
async def upcoming_holidays(
    country: str = Query("ES", min_length=2, max_length=2),
    region: str | None = Query(None, description="Region code", examples=["ES-CT"]),
):
    """Festius propers creuats amb obres temàtiques del catàleg."""
    country_code = country.upper()
    has_holidays_col = "holidays" in await db.list_collection_names()
    holidays = []

    if has_holidays_col:
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        query: dict = {"country": country_code, "date": {"$gte": today}}
        if region:
            query["regions"] = {"$in": [region.upper(), []]}

        raw_holidays = (
            await db.holidays.find(query, {"_id": 0})
            .sort("date", 1)
            .limit(20)
            .to_list(None)
        )

        # Cache per tema per no repetir consultes a MongoDB si hi ha diversos festius del mateix tipus
        theme_cache: dict[str, dict] = {}
        for h in raw_holidays:
            kind = kind_of_holiday(h.get("name", ""))
            entry = {
                **h,
                "suggested_genres": [g.value for g in kind.genres],
                "theme": kind.theme,
            }
            if kind.theme:
                if kind.theme not in theme_cache:
                    movies = (
                        await db.movies.find(
                            {"themes": kind.theme},
                            {"_id": 0, "tmdb_id": 1, "title": 1, "poster_url": 1, "genres": 1},
                        )
                        .sort("popularity", -1)
                        .limit(5)
                        .to_list(None)
                    )
                    books = (
                        await db.books.find(
                            {"themes": kind.theme},
                            {"_id": 0, "ol_key": 1, "title": 1, "cover_url": 1, "genres": 1},
                        )
                        .limit(5)
                        .to_list(None)
                    )
                    theme_cache[kind.theme] = {"movies": movies, "books": books}
                entry["themed_movies"] = theme_cache[kind.theme]["movies"]
                entry["themed_books"] = theme_cache[kind.theme]["books"]
            else:
                entry["themed_movies"] = []
                entry["themed_books"] = []
            holidays.append(entry)

    return {
        "country": country_code,
        "region": region.upper() if region else None,
        "holidays": holidays,
        "incomplete_data": not has_holidays_col or len(holidays) == 0,
        "missing_sources": [] if has_holidays_col else ["holidays"],
    }


@router.get(
    "/weather/trends",
    summary="Weather and mood trends over time",
    description=(
        "Returns a paginated historical series (skip, limit) from weather_obs "
        "ordered from newest to oldest, including temperature, weather_code, mood, and observed_at."
    ),
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "total": 7,
                        "skip": 0,
                        "limit": 20,
                        "series": [
                            {
                                "region_key": "41.50_0.50",
                                "temperature": 12.7,
                                "weather_code": 3,
                                "mood": "reflexiu",
                                "observed_at": "2026-12-20T14:30:00+00:00",
                            }
                        ],
                        "incomplete_data": False,
                    }
                }
            }
        }
    },
)
async def weather_trends(
    region_key: str | None = Query(None, examples=["41.50_0.50"]),
    from_dt: datetime | None = Query(None, alias="from", examples=["2026-12-19T00:00:00Z"]),
    to_dt: datetime | None = Query(None, alias="to", examples=["2026-12-20T23:59:59"]),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """Tendències d'estats d'ànim i temperatures a partir de l'històric (weather_obs)."""
    from_dt, to_dt = _validate_date_range(from_dt, to_dt)

    query: dict = {}
    if region_key:
        query["region_key"] = region_key
    if from_dt or to_dt:
        query["observed_at"] = {}
        if from_dt:
            query["observed_at"]["$gte"] = from_dt
        if to_dt:
            query["observed_at"]["$lte"] = to_dt

    total = await db.weather_obs.count_documents(query)
    docs = (
        await db.weather_obs.find(query, {"_id": 0})
        .sort("observed_at", -1)
        .skip(skip)
        .limit(limit)
        .to_list(None)
    )

    series = [
        {
            "region_key": d.get("region_key"),
            "temperature": d.get("temperature"),
            "weather_code": d.get("weather_code"),
            "mood": mood_for_weather(d.get("weather_code", 0)),
            "observed_at": d.get("observed_at"),
        }
        for d in docs
    ]

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "series": series,
        "incomplete_data": total == 0,
    }


@router.get(
    "/usage",
    summary="Usage statistics and ETL runs (admin only)",
    description=(
        "Returns the latest ETL runs from etl_runs, accumulated endpoint statistics "
        "from request_stats, and per-user statistics from user_request_stats: "
        "count (total requests), errors (status >= 400), avg_ms (average latency in ms), and last_seen."
    ),
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "etl_runs": [
                            {
                                "source": "open-meteo",
                                "read": 41,
                                "saved": 41,
                                "errors": [],
                            }
                        ],
                        "request_stats": [
                            {
                                "method": "GET",
                                "path": "/analytics/map",
                                "count": 2,
                                "errors": 0,
                                "avg_ms": 268.2,
                                "last_status": 200,
                            }
                        ],
                        "user_stats": [
                            {
                                "user_id": "665f1a2b3c4d5e6f7a8b9c0d",
                                "count": 5,
                                "errors": 0,
                                "avg_ms": 142.5,
                                "last_status": 200,
                            }
                        ],
                        "request_stats_available": True,
                        "user_stats_available": True,
                        "incomplete_data": False,
                        "missing_sources": [],
                    }
                }
            }
        }
    },
)
async def analytics_usage(
    limit: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    """Estadístiques d'ETL i d'ús (només admin)."""
    runs = (
        await db.etl_runs.find({}, {"_id": 0})
        .sort("finished_at", -1)
        .limit(limit)
        .to_list(None)
    )
    collections = await db.list_collection_names()
    has_stats = "request_stats" in collections
    stats = []
    if has_stats:
        raw_stats = (
            await db.request_stats.find({}, {"_id": 0})
            .sort("count", -1)
            .limit(limit)
            .to_list(None)
        )
        for s in raw_stats:
            count = s.get("count", 0)
            avg_ms = round(s.get("total_ms", 0.0) / count, 1) if count else 0.0
            stats.append({**s, "avg_ms": avg_ms})

    has_user_stats = "user_request_stats" in collections
    user_stats = []
    if has_user_stats:
        raw_user_stats = (
            await db.user_request_stats.find({}, {"_id": 0})
            .sort("count", -1)
            .limit(limit)
            .to_list(None)
        )
        for u in raw_user_stats:
            count = u.get("count", 0)
            avg_ms = round(u.get("total_ms", 0.0) / count, 1) if count else 0.0
            user_stats.append({**u, "avg_ms": avg_ms})

    missing = []
    if not has_stats:
        missing.append("request_stats")
    if not has_user_stats:
        missing.append("user_request_stats")

    return {
        "etl_runs": runs,
        "request_stats": stats,
        "user_stats": user_stats,
        "request_stats_available": has_stats,
        "user_stats_available": has_user_stats,
        "incomplete_data": bool(missing),
        "missing_sources": missing,
    }