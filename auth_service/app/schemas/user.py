"""Pydantic validation rules (same rules as the old REST project)."""
import re

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    user_id: str = Field(min_length=4, max_length=150)
    email: EmailStr
    password: str = Field(min_length=6)

    @field_validator("user_id")
    @classmethod
    def _user_id(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_]+", v):
            raise ValueError("userId can contain only letters, numbers and underscore")
        return v


class _PasswordChange(BaseModel):
    user_id: str
    token: str
    new_password: str
    confirm_password: str

    @field_validator("confirm_password")
    @classmethod
    def _match(cls, v, info):
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("Passwords do not match")
        return v


class PasswordChangeIn(_PasswordChange):
    new_password: str = Field(min_length=6)


class SecurePasswordChangeIn(_PasswordChange):
    current_password: str
    new_password: str = Field(min_length=8)
