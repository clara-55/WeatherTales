from datetime import timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from app.core.config import ACCESS_MINUTES, REFRESH_DAYS
from app.core.security import DUMMY_HASH, create_token, hasher
from app.db.mongo import db
from app.users.models import UserCreate, UserInDB, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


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

    user_id = str(user["_id"])
    access, _, _ = create_token(user_id, "access", timedelta(minutes=ACCESS_MINUTES))
    refresh, jti, expires = create_token(user_id, "refresh", timedelta(days=REFRESH_DAYS))
    await db.refresh_tokens.insert_one({"jti": jti, "user_id": user_id, "expires_at": expires})
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}