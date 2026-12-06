"""Unit tests for the profile/password-change schemas and logic (no database)."""

from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app import crud
from app.models.user import User
from app.schemas.user import PasswordChange, UserUpdate


# ---------- UserUpdate (PATCH /users/me) ----------

def test_user_update_accepts_only_username():
    update = UserUpdate(username="new_name")
    assert update.username == "new_name" and update.email is None


def test_user_update_accepts_only_email():
    update = UserUpdate(email="new@example.com")
    assert update.email == "new@example.com" and update.username is None


def test_user_update_rejects_empty_update():
    with pytest.raises(ValidationError, match="provide a username or an email"):
        UserUpdate()


@pytest.mark.parametrize("data", [
    {"username": "ab"},
    {"username": "bad name"},
    {"username": "a" * 51},
    {"email": "not-an-email"},
])
def test_user_update_rejects_invalid_values(data):
    with pytest.raises(ValidationError):
        UserUpdate(**data)


# ---------- PasswordChange (POST /users/me/password) ----------

def test_password_change_valid():
    change = PasswordChange(current_password="OldPass123", new_password="NewPass456", confirm_new_password="NewPass456")
    assert change.new_password == "NewPass456"


@pytest.mark.parametrize("new_password", ["short1", "allletters", "12345678", "a" * 65 + "1"])
def test_password_change_rejects_weak_new_password(new_password):
    with pytest.raises(ValidationError):
        PasswordChange(current_password="OldPass123", new_password=new_password, confirm_new_password=new_password)


def test_password_change_rejects_mismatched_confirmation():
    with pytest.raises(ValidationError, match="do not match"):
        PasswordChange(current_password="OldPass123", new_password="NewPass456", confirm_new_password="NewPass789")


def test_password_change_rejects_reusing_current_password():
    with pytest.raises(ValidationError, match="must be different"):
        PasswordChange(current_password="SamePass123", new_password="SamePass123", confirm_new_password="SamePass123")


# ---------- crud.change_password with a fake session ----------

def make_user(password="OldPass123"):
    user = User(username="alice", email="alice@example.com")
    user.set_password(password)
    return user


def test_change_password_hashes_new_password_and_commits():
    user, db = make_user(), MagicMock()
    old_hash = user.password_hash

    crud.change_password(db, user, "OldPass123", "NewPass456")

    assert user.password_hash != old_hash
    assert user.password_hash != "NewPass456"  # stored as a hash, never plain text
    assert user.check_password("NewPass456")
    assert not user.check_password("OldPass123")
    db.commit.assert_called_once()


def test_change_password_with_wrong_current_password_changes_nothing():
    user, db = make_user(), MagicMock()
    old_hash = user.password_hash

    with pytest.raises(crud.IncorrectPasswordError):
        crud.change_password(db, user, "WrongPass999", "NewPass456")

    assert user.password_hash == old_hash
    db.commit.assert_not_called()