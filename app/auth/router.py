from datetime import timedelta

from bson import ObjectId
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from app.core.config import ACCESS_MINUTES, REFRESH_DAYS
from app.core.security import DUMMY_HASH, create_token, decode_token, hasher
from app.db.mongo import db
from app.users.models import UserCreate, UserInDB, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


async def issue_tokens(user_id: str) -> dict:
    access, _, _ = create_token(user_id, "access", timedelta(minutes=ACCESS_MINUTES))
    refresh, jti, expires = create_token(user_id, "refresh", timedelta(days=REFRESH_DAYS))
    await db.refresh_tokens.insert_one({"jti": jti, "user_id": user_id, "expires_at": expires})
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}


@router.post("/register", response_model=UserOut, status_code=201)
async def register(data: UserCreate):
    user = UserInDB(
        email=data.email.lower(),
        name=data.name,
        password_hash=hasher.hash(data.password),
        preferences=data.preferences,
    )
    try:
        result = await db.users.insert_one(user.model_dump())
    except DuplicateKeyError:
        raise HTTPException(409, "Aquest correu ja està registrat")
    return UserOut(id=str(result.inserted_id), **user.model_dump())


@router.post("/login")
async def login(data: LoginRequest):
    user = await db.users.find_one({"email": data.email.lower(), "deleted_at": None})
    # Es verifica sempre un hash, perquè el temps de resposta no delati si el correu existeix
    valid = hasher.verify(data.password, user["password_hash"] if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401, "Credencials incorrectes")
    return await issue_tokens(str(user["_id"]))


@router.post("/refresh")
async def refresh(data: RefreshRequest):
    payload = decode_token(data.refresh_token, "refresh")
    # Cada refresh token només serveix una vegada
    used = await db.refresh_tokens.delete_one({"jti": payload["jti"]})
    user = await db.users.find_one({"_id": ObjectId(payload["sub"]), "deleted_at": None})
    if used.deleted_count == 0 or not user:
        raise HTTPException(401, "Token no vàlid")
    return await issue_tokens(payload["sub"])


@router.post("/logout", status_code=204)
async def logout(data: RefreshRequest):
    payload = decode_token(data.refresh_token, "refresh")
    await db.refresh_tokens.delete_one({"jti": payload["jti"]})