from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import JWT_SECRET

hasher = PasswordHash.recommended()
DUMMY_HASH = hasher.hash("contrasenya-falsa")


def create_token(user_id: str, kind: str, lifetime: timedelta) -> tuple[str, str, datetime]:
    jti = str(uuid4())
    expires = datetime.now(timezone.utc) + lifetime
    payload = {"sub": user_id, "type": kind, "jti": jti, "exp": expires}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256"), jti, expires