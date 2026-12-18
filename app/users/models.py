from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.genres import Genre


class Role(str, Enum):
    ADMIN = "admin"
    USER = "user"


class Preferences(BaseModel):
    genres: list[Genre] = Field(default_factory=list)

    @field_validator("genres")
    @classmethod
    def check_genres(cls, genres):
        if len(genres) != len(set(genres)):
            raise ValueError("Hi ha gèneres repetits")
        if genres and not 3 <= len(genres) <= 5:
            raise ValueError("Cal triar entre 3 i 5 gèneres")
        return genres


class UserCreate(BaseModel):
    """El que s'envia en registrar-se."""
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    name: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    preferences: Preferences = Field(default_factory=Preferences)


class UserUpdate(BaseModel):
    """El que un usuari pot canviar. Tot és opcional."""
    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    name: str | None = Field(default=None, min_length=2, max_length=50)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    preferences: Preferences | None = None


class UserAdminUpdate(UserUpdate):
    """Només un admin pot canviar el rol."""
    role: Role | None = None

class RoleUpdate(BaseModel):
    """Només porta el rol. Cap altre camp."""
    model_config = ConfigDict(extra="forbid")

    role: Role


class UserOut(BaseModel):
    """El que retorna l'API: mai la contrasenya ni el hash."""
    id: str
    email: EmailStr
    name: str
    role: Role
    preferences: Preferences
    created_at: datetime


class UserInDB(BaseModel):
    """El que es guarda a Mongo."""
    email: EmailStr
    name: str
    password_hash: str
    role: Role = Role.USER
    preferences: Preferences = Field(default_factory=Preferences)
    taste_profile: dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: datetime | None = None  # soft delete