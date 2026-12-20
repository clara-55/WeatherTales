from datetime import datetime, timezone

from app.clients.http import ExternalAPIError, get_json
from app.core.config import TMDB_TOKEN
from app.core.culture import THEMES
from app.core.genres import TMDB_GENRES
from app.db.mongo import db
from app.etl.runs import save_run

DISCOVER_URL = "https://api.themoviedb.org/3/discover/movie"
PAGES_PER_GENRE = 2
GENRES_BY_ID = {tmdb_id: genre.value for genre, tmdb_id in TMDB_GENRES.items()}

async def fetch_movies(filters: dict, page: int) -> list[dict]:
    """Ask TMDB for one page of the most popular movies that match the filters"""
    params = {
        **filters,
        "page": page,
        "sort_by": "popularity.desc",
        "language": "es-ES"
    }
    headers = {"Authorization": f"Bearer {TMDB_TOKEN}"}
    data = await get_json(DISCOVER_URL, params=params, headers=headers)
    return data["results"]

def clean_movie(movie: dict) -> dict:
    """Keep only the fields we need and translate the genre to ours."""
    return {
        "tmdb_id": movie["id"],
        "title": movie["title"],
        "overview": movie.get("overview", ""),
        "genres": [GENRES_BY_ID[g] for g in movie["genre_ids"] if g in GENRES_BY_ID],
        "language": movie.get("original_language"),
        "release_date": movie.get("release_date"),
        "popularity": movie.get("popularity", 0),
        "vote_average": movie.get("vote_average", 0),
        "vote_count": movie.get("vote_count", 0),
        "poster_path": movie.get("poster_path"),
        "fetched_at": datetime.now(timezone.utc),
    }

async def save_movie(movie: dict, theme: str | None = None) -> bool:
    """Insert the movie, or update it if it already exists. True when it was new."""
    update = {"$set": movie}
    if theme:
        update["$addToSet"] = {"themes": theme}
    result = await db.movies.update_one(
        {"tmdb_id": movie["tmdb_id"]},
        update,
        upsert=True
    )
    # Mongo only gives an upserted_id when the upsert inserted a new document
    return result.upserted_id is not None

async def run_movies_etl(run_id: str | None = None) -> dict:
    """Refresh the movies catalogue and record the execution."""
    started_at = datetime.now(timezone.utc)
    read = saved = inserted = 0
    errors = []
     # One search per genre, plus one per holiday theme
    searches = [({"with_genres": genre_id}, None) for genre_id in TMDB_GENRES.values()]
    searches += [({"with_keywords": theme.tmdb_keyword}, name) for name, theme in THEMES.items()]
    for filters, theme in searches:
        for page in range(1, PAGES_PER_GENRE + 1):
            try:
                movies = await fetch_movies(filters, page)
                read += len(movies)
                for movie in movies:
                    inserted += await save_movie(clean_movie(movie), theme)
                    saved += 1
            except ExternalAPIError as error:
                errors.append(str(error))
            except Exception as error:
                # Same as the books ETL: log the failure instead of losing the whole run
                errors.append(f"genre {filters} page {page}: {type(error).__name__}: {error}")
    return await save_run("tmdb", started_at, read, saved, errors, run_id, inserted)