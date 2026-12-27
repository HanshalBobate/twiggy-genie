from datetime import datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


DietType = Literal["veg", "jain", "eggetarian", "nonveg", "vegan"]
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")


class SignupRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    budget: int | None = Field(default=None, ge=0)

    @field_validator("email")
    @classmethod
    def _validate_email_format(cls, value: str) -> str:
        cleaned = value.strip()
        if not _EMAIL_RE.fullmatch(cleaned) or ".." in cleaned:
            raise ValueError("Invalid email address format.")
        return cleaned.lower()


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    diet: DietType | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    budget: int | None = Field(default=None, ge=0)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    diet: str
    allergens: list[str]
    city: str | None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None
    budget_paise: int | None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str | None
    is_active: bool
    created_at: datetime
    profile: UserProfileOut | None = None


class EvalTokenRequest(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str | None = Field(default=None, max_length=100)
    budget: int | None = Field(default=None, ge=0)


class EvalTokenResponse(BaseModel):
    token: str
