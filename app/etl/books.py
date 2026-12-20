import asyncio
from datetime import datetime, timezone

from app.clients.http import ExternalAPIError, get_json
from app.core.culture import THEMES
from app.core.genres import OPENLIBRARY_SUBJECTS
from app.db.mongo import db
from app.etl.runs import save_run

# The search, and not /subjects/{subject}.json: on 2026-12-20 it took 1 s instead of 31 s
SEARCH_URL = "https://openlibrary.org/search.json"
SEARCH_FIELDS = "key,title,author_name,first_publish_year,edition_count,cover_i,subject"
BOOKS_PER_SUBJECT = 50
BOOKS_PER_THEME = 100   # more, because the title filter drops many of them
# Open Library asks automated clients to say who they are and to go slowly:
# we identify ourselves and wait between calls instead of firing them all at once.
HEADERS = {"User-Agent": "WeatherTales/0.1 (university project)"}
PAUSE_SECONDS = 1
# Open Library can be slow. No user waits for this ETL, so it can be more patient than the rest
TIMEOUT_SECONDS = 30
GENRE_BY_SUBJECT = {subject: genre.value for genre, subject in OPENLIBRARY_SUBJECTS.items()}


async def fetch_books(subject: str, limit: int = BOOKS_PER_SUBJECT) -> list[dict]:
    """Ask Open Library for the works of one subject, the ones with most editions first."""
    params = {
        "subject": subject.replace("_", " "),
        "sort": "editions",  # our popularity signal, so we get the best known ones
        "fields": SEARCH_FIELDS,
        "limit": limit,
    }
    data = await get_json(SEARCH_URL, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    return data["docs"]


def genres_from_subjects(subjects: list[str], asked_genre: str | None) -> list[str]:
    """Translate Open Library's free-text subjects into our genres.

    The genre we asked for is always in. Others are added when one of our
    subjects appears in the work's subject list, e.g. "Fiction, fantasy, general".
    """
    found = {asked_genre} if asked_genre else set()
    text = " | ".join(subjects).lower()
    for subject, genre in GENRE_BY_SUBJECT.items():
        if subject.replace("_", " ") in text:
            found.add(genre)
    return sorted(found)


def clean_book(work: dict, asked_genre: str | None) -> dict:
    """Keep only the fields we need."""
    return {
        "ol_key": work["key"],
        "title": work["title"],
        "authors": work.get("author_name", []),
        "genres": genres_from_subjects(work.get("subject", []), asked_genre),
        "first_publish_year": work.get("first_publish_year"),
        # Open Library gives no votes here: the number of editions is our popularity signal
        "edition_count": work.get("edition_count", 0),
        "cover_id": work.get("cover_i"),
        "fetched_at": datetime.now(timezone.utc),
    }

def is_about(work: dict, title_words: tuple[str, ...]) -> bool:
    """True when the title names the theme. The subject alone is too noisy."""
    title = work["title"].lower()
    return any(word in title for word in title_words)


async def save_book(book: dict, theme: str | None = None) -> bool:
    """Insert the book, or update it if it already exists. True when it was new.

    Genres are added with $addToSet: the same book can come from two subjects
    (fantasy and adventure) and must keep both, never be stored twice.
    """
    genres = book.pop("genres")
    to_add = {"genres": {"$each": genres}}
    if theme:
        to_add["themes"] = theme
    result = await db.books.update_one(
        {"ol_key": book["ol_key"]},
        {"$set": book, "$addToSet": to_add},
        upsert=True,
    )
    return result.upserted_id is not None

async def run_books_etl(run_id: str | None = None) -> dict:
    """Refresh the books catalogue and record the execution."""
    started_at = datetime.now(timezone.utc)
    read = saved = inserted = 0
    errors = []
    for subject, genre in GENRE_BY_SUBJECT.items():
        try:
            works = await fetch_books(subject)
            read += len(works)
            for work in works:
                inserted += await save_book(clean_book(work, genre))
                saved += 1
        except ExternalAPIError as error:
            errors.append(str(error))
        except Exception as error:
            # A malformed work or a database error must not kill the run before it is logged:
            # record it, skip this subject and go on with the next one
            errors.append(f"{subject}: {type(error).__name__}: {error}")
        await asyncio.sleep(PAUSE_SECONDS)
    for name, theme in THEMES.items():
        try:
            works = await fetch_books(theme.subject, BOOKS_PER_THEME)
            read += len(works)
            for work in works:
                if is_about(work, theme.title_words):
                    inserted += await save_book(clean_book(work, None), name)
                    saved += 1
        except ExternalAPIError as error:
            errors.append(str(error))
        except Exception as error:
            errors.append(f"{name}: {type(error).__name__}: {error}")
        await asyncio.sleep(PAUSE_SECONDS)
    return await save_run("open-library", started_at, read, saved, errors, run_id, inserted)
