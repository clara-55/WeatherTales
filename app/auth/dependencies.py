from bson import ObjectId
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token
from app.db.mongo import db
from app.users.models import Role

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    if creds is None:
        raise HTTPException(401, "Cal iniciar sessió")
    payload = decode_token(creds.credentials, "access")
    user = await db.users.find_one({"_id": ObjectId(payload["sub"]), "deleted_at": None})
    if not user:
        raise HTTPException(401, "Token no vàlid")
    return user


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != Role.ADMIN:
        raise HTTPException(403, "Cal ser administrador")
    return user