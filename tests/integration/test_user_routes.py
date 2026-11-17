"""Integration tests for user registration and login routes."""

import pytest

from app import crud
from app.auth import decode_access_token

ALICE = {"username": "alice", "email": "alice@example.com", "password": "SecurePass123"}


def register(client, data=ALICE):
    return client.post("/users/register", json=data)


def test_register_saves_hashed_user_in_db(client, db):
    response = register(client)
    assert response.status_code == 201

    stored = crud.get_user_by_username(db, "alice")
    assert stored is not None
    assert stored.email == "alice@example.com"
    assert stored.password_hash != "SecurePass123"
    assert stored.check_password("SecurePass123")


def test_login_with_username_returns_valid_token(client):
    user_id = register(client).json()["id"]
    response = client.post("/users/login", json={"username": "alice", "password": "SecurePass123"})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "alice"
    assert "password_hash" not in body["user"]
    assert decode_access_token(body["access_token"]) == user_id


def test_login_with_email(client):
    register(client)
    response = client.post("/users/login", json={"username": "alice@example.com", "password": "SecurePass123"})
    assert response.status_code == 200


@pytest.mark.parametrize("username, password", [
    ("alice", "WrongPass123"),
    ("nobody", "SecurePass123"),
])
def test_login_with_bad_credentials_returns_401(client, username, password):
    register(client)
    response = client.post("/users/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


@pytest.mark.parametrize("body", [
    {"username": "alice"},
    {"password": "SecurePass123"},
    {"username": "", "password": "SecurePass123"},
])
def test_login_with_missing_fields_returns_422(client, body):
    assert client.post("/users/login", json=body).status_code == 422