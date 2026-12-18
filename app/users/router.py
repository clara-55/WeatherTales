from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.auth.dependencies import get_current_user, require_admin
from app.core.security import hasher
from app.db.mongo import db
from app.users.models import Role, UserOut, UserUpdate, RoleUpdate

router = APIRouter(prefix="/users", tags=["users"])


def to_out(doc: dict) -> UserOut:
    return UserOut(id=str(doc["_id"]), **doc)


def parse_id(user_id: str) -> ObjectId:
    try:
        return ObjectId(user_id)
    except InvalidId:
        raise HTTPException(404, "Usuari no trobat")


def check_access(current: dict, user_id: str):
    """Un usuari només pot tocar el seu compte; un admin, tots."""
    if str(current["_id"]) != user_id and current["role"] != Role.ADMIN:
        raise HTTPException(403, "No tens permís per fer això")


@router.get("", response_model=list[UserOut])
async def list_users(
    role: Role | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(require_admin),
):
    query = {"deleted_at": None}
    if role:
        query["role"] = role.value
    cursor = db.users.find(query).sort("created_at", 1).skip(skip).limit(limit)
    return [to_out(doc) async for doc in cursor]

@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: str, current: dict = Depends(get_current_user)):
    check_access(current, user_id)
    doc = await db.users.find_one({"_id": parse_id(user_id), "deleted_at": None})
    if not doc:
        raise HTTPException(404, "Usuari no trobat")
    return to_out(doc)


@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str, data: UserUpdate, current: dict = Depends(get_current_user)
):
    check_access(current, user_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise HTTPException(400, "No hi ha cap canvi")
    if "password" in changes:
        changes["password_hash"] = hasher.hash(changes.pop("password"))
    if "email" in changes:
        changes["email"] = changes["email"].lower()

    try:
        doc = await db.users.find_one_and_update(
            {"_id": parse_id(user_id), "deleted_at": None},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        raise HTTPException(409, "Aquest correu ja està registrat")
    if not doc:
        raise HTTPException(404, "Usuari no trobat")
    return to_out(doc)


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: str, current: dict = Depends(get_current_user)):
    check_access(current, user_id)
    result = await db.users.update_one(
        {"_id": parse_id(user_id), "deleted_at": None},
        {"$set": {"deleted_at": datetime.now(timezone.utc)}},
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Usuari no trobat")
    await db.refresh_tokens.delete_many({"user_id": user_id})  # tanca totes les sessions

@router.put("/{user_id}/role", response_model=UserOut)
async def change_role(
    user_id: str, data: RoleUpdate, admin: dict = Depends(require_admin)
):
    if str(admin["_id"]) == user_id and data.role != Role.ADMIN:
        raise HTTPException(400, "No et pots treure el rol d'administrador a tu mateixa")
    doc = await db.users.find_one_and_update(
        {"_id": parse_id(user_id), "deleted_at": None},
        {"$set": {"role": data.role.value}},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        raise HTTPException(404, "Usuari no trobat")
    return to_out(doc)