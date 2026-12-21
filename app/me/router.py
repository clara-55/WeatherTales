from datetime import datetime, timezone
from enum import Enum

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from app.auth.dependencies import get_current_user
from app.core.genres import Genre
from app.db.mongo import db
from app.recommendations.engine import public_fields

router = APIRouter(prefix="/me", tags=["me"])


class FeedbackAction(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"
    READ = "read"
    WANT_TO_READ = "want_to_read"


class ItemType(str, Enum):
    BOOK = "book"
    MOVIE = "movie"


class FeedbackCreate(BaseModel):
    item_id: str = Field(min_length=1, max_length=200)
    item_type: ItemType
    action: FeedbackAction
    genres: list[Genre] = Field(default_factory=list, max_length=10)


def compute_taste_profile(explicit_genres: list[str], feedback_docs: list[dict]) -> dict[str, float]:
    explicit_set = set(explicit_genres)
    positives: dict[str, float] = {g.value: 0.0 for g in Genre}
    negatives: dict[str, float] = {g.value: 0.0 for g in Genre}

    for doc in feedback_docs:
        action = doc.get("action")
        for g in doc.get("genres", []):
            if g not in positives:
                continue
            if action == FeedbackAction.LIKE.value:
                positives[g] += 1.0
            elif action == FeedbackAction.WANT_TO_READ.value:
                positives[g] += 1.0
            elif action == FeedbackAction.READ.value:
                positives[g] += 0.5
            elif action == FeedbackAction.DISLIKE.value:
                negatives[g] += 1.0

    profile: dict[str, float] = {}
    for g in Genre:
        key = g.value
        explicit_val = 1.0 if key in explicit_set else 0.0
        pos = positives[key]
        neg = negatives[key]
        smoothed = (pos + 1.0) / (pos + neg + 2.0)
        profile[key] = round(0.5 * explicit_val + 0.5 * smoothed, 4)
    return profile


def chosen_genres(user: dict) -> list[str]:
    """Genres the user picked at sign-up or in the profile."""
    return [
        g.value if hasattr(g, "value") else g
        for g in user.get("preferences", {}).get("genres", [])
    ]


async def recalculate_taste_profile(user: dict) -> dict[str, float]:
    user_id = str(user["_id"])
    docs = await db.user_feedback.find({"user_id": user_id}).to_list(None)
    profile = compute_taste_profile(chosen_genres(user), docs)
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"taste_profile": profile}})
    return profile


@router.post("/feedback", status_code=201)
async def create_feedback(data: FeedbackCreate, user: dict = Depends(get_current_user)):
    user_id = str(user["_id"])
    opposite = (
        FeedbackAction.DISLIKE.value
        if data.action == FeedbackAction.LIKE
        else FeedbackAction.LIKE.value
        if data.action == FeedbackAction.DISLIKE
        else None
    )
    if opposite:
        conflict = await db.user_feedback.find_one(
            {"user_id": user_id, "item_id": data.item_id, "action": opposite}
        )
        if conflict:
            raise HTTPException(
                409,
                f"Ja tens un '{opposite}' per a aquest ítem; elimina'l abans de registrar '{data.action.value}'",
            )

    doc = {
        "user_id": user_id,
        "item_id": data.item_id,
        "item_type": data.item_type.value,
        "action": data.action.value,
        "genres": [g.value for g in data.genres],
        "created_at": datetime.now(timezone.utc),
    }
    try:
        res = await db.user_feedback.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Aquesta acció ja està registrada per a aquest ítem")

    profile = await recalculate_taste_profile(user)
    return {"id": str(res.inserted_id), "taste_profile": profile}


@router.delete("/feedback/{feedback_id}", status_code=204)
async def delete_feedback(feedback_id: str, user: dict = Depends(get_current_user)):
    try:
        oid = ObjectId(feedback_id)
    except InvalidId:
        raise HTTPException(404, "Feedback no trobat")

    res = await db.user_feedback.delete_one({"_id": oid, "user_id": str(user["_id"])})
    if res.deleted_count == 0:
        raise HTTPException(404, "Feedback no trobat")
    await recalculate_taste_profile(user)


async def catalogue_works(entries: list[dict]) -> dict[tuple[str, str], dict]:
    """Title, cover, authors or year of each marked item, looked up in the catalogue.

    Feedback only keeps the item id. One query per kind, not one per item. An item that is no longer in
    the catalogue is left out. TMDB ids are numbers in the catalogue and text in user_feedback.
    """
    book_ids = [e["item_id"] for e in entries if e["item_type"] == "book"]
    movie_ids = [int(e["item_id"]) for e in entries if e["item_type"] == "movie" and e["item_id"].isdigit()]
    works = {}
    if book_ids:
        for doc in await db.books.find({"ol_key": {"$in": book_ids}}, {"_id": 0}).to_list(None):
            works[("book", doc["ol_key"])] = public_fields(doc, "book")
    if movie_ids:
        for doc in await db.movies.find({"tmdb_id": {"$in": movie_ids}}, {"_id": 0}).to_list(None):
            works[("movie", str(doc["tmdb_id"]))] = public_fields(doc, "movie")
    return works


@router.get("/library")
async def get_library(
    status: str = Query(..., pattern="^(want_to_read|read)$"),
    user: dict = Depends(get_current_user),
):
    docs = (
        await db.user_feedback.find({"user_id": str(user["_id"]), "action": status})
        .sort("created_at", -1)
        .to_list(None)
    )
    items = [
        {
            "id": str(d["_id"]),
            "item_id": d["item_id"],
            "item_type": d["item_type"],
            "genres": d.get("genres", []),
            "created_at": d["created_at"],
        }
        for d in docs
    ]
    works = await catalogue_works(items)
    for item in items:
        item["work"] = works.get((item["item_type"], item["item_id"]))  # None if it left the catalogue
    return {"status": status, "count": len(items), "items": items}


@router.get("/insights")
async def get_insights(user: dict = Depends(get_current_user)):
    user_id = str(user["_id"])
    docs = await db.user_feedback.find({"user_id": user_id}).to_list(None)
    # Computed now instead of reading the saved taste_profile, which only changes on each feedback:
    # after a change of genres in the profile it would still show the old tastes
    profile = compute_taste_profile(chosen_genres(user), docs)

    top_genres = sorted(profile.items(), key=lambda kv: kv[1], reverse=True)[:3]
    counts = {"like": 0, "dislike": 0, "read": 0, "want_to_read": 0}
    for d in docs:
        if d["action"] in counts:
            counts[d["action"]] += 1

    has_taste = bool(docs) or bool(user.get("preferences", {}).get("genres"))
    return {
        "has_taste_profile": has_taste,
        "summary": (
            "Encara no coneixem els teus gustos"
            if not has_taste
            else f"Gèneres principals: {', '.join(g for g, _ in top_genres)}"
        ),
        "top_genres": [{"genre": g, "score": s} for g, s in top_genres],
        "counts": counts,
        "taste_profile": profile,
    }