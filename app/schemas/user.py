"""Pydantic schemas for users: registration, login, profile updates and password changes."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.-]+")


def check_username(value: str) -> str:
    """Allow only letters, digits, dots, hyphens and underscores in a username."""
    if not USERNAME_PATTERN.fullmatch(value):
        raise ValueError("username may only contain letters, digits, '.', '-' and '_'")
    return value


def check_password_strength(value: str) -> str:
    """Require at least one letter and one digit (length is checked by Field)."""
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("password must contain at least one letter and one digit")
    return value


class UserBase(BaseModel):
    """Fields shared by every user schema."""

    username: str = Field(min_length=3, max_length=50, examples=["alice"])
    email: EmailStr = Field(examples=["alice@example.com"])

    @field_validator("username")
    @classmethod
    def username_is_valid(cls, value: str) -> str:
        return check_username(value)


class UserCreate(UserBase):
    """Data a client sends to register. Includes the plain-text password."""

    password: str = Field(min_length=8, max_length=64, examples=["SecurePass123"])

    @field_validator("password")
    @classmethod
    def password_is_strong(cls, value: str) -> str:
        return check_password_strength(value)


class UserRead(UserBase):
    """Data returned to clients. Never includes the password or its hash."""

    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    """Credentials sent to log in. The username field also accepts an email."""

    username: str = Field(min_length=1, examples=["alice"])
    password: str = Field(min_length=1, examples=["SecurePass123"])


class Token(BaseModel):
    """Returned after a successful login."""

    access_token: str
    token_type: str = "bearer"
    user: UserRead


# ---------- Final project: profile and password change ----------

class UserUpdate(BaseModel):
    """Partial profile update (PATCH): send only the fields to change."""

    username: str | None = Field(default=None, min_length=3, max_length=50, examples=["alice2"])
    email: EmailStr | None = Field(default=None, examples=["alice2@example.com"])

    @field_validator("username")
    @classmethod
    def username_is_valid(cls, value: str | None) -> str | None:
        return None if value is None else check_username(value)

    @model_validator(mode="after")
    def at_least_one_field(self) -> "UserUpdate":
        """An empty update is almost certainly a client mistake, so reject it."""
        if self.username is None and self.email is None:
            raise ValueError("provide a username or an email to update")
        return self


class PasswordChange(BaseModel):
    """Data needed to change a password. The current password must be re-entered."""

    current_password: str = Field(min_length=1, examples=["SecurePass123"])
    new_password: str = Field(min_length=8, max_length=64, examples=["NewSecure456"])
    confirm_new_password: str = Field(min_length=1, examples=["NewSecure456"])

    @field_validator("new_password")
    @classmethod
    def new_password_is_strong(cls, value: str) -> str:
        return check_password_strength(value)

    @model_validator(mode="after")
    def passwords_are_consistent(self) -> "PasswordChange":
        """The confirmation must match, and the new password must differ from the old one."""
        if self.new_password != self.confirm_new_password:
            raise ValueError("new password and confirmation do not match")
        if self.new_password == self.current_password:
            raise ValueError("new password must be different from the current password")
        return self


class MessageResponse(BaseModel):
    """A simple confirmation message."""

    message: str