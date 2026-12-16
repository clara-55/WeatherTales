from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from fastapi import HTTPException

from app.core.config import JWT_SECRET

hasher = PasswordHash.recommended()
DUMMY_HASH = hasher.hash("contrasenya-falsa")


def create_token(user_id: str, kind: str, lifetime: timedelta) -> tuple[str, str, datetime]:
    jti = str(uuid4())
    expires = datetime.now(timezone.utc) + lifetime
    payload = {"sub": user_id, "type": kind, "jti": jti, "exp": expires}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256"), jti, expires

def decode_token(token: str, kind: str) -> dict:
    error = HTTPException(401, "Token no vàlid")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"],
                             options={"require": ["sub", "type", "jti", "exp"]})
    except jwt.InvalidTokenError:
        raise error
    if payload["type"] != kind:
        raise error
    return payload