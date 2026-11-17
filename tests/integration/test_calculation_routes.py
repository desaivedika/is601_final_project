"""Integration tests for the calculation BREAD routes (real PostgreSQL)."""

import pytest

from app.models.calculation import Calculation


def auth_headers(client, username="alice"):
    """Register a user, log in, and return an Authorization header."""
    client.post("/users/register", json={
        "username": username, "email": f"{username}@example.com", "password": "SecurePass123",
    })
    token = client.post("/users/login", json={"username": username, "password": "SecurePass123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def headers(client):
    return auth_headers(client)


def test_full_bread_flow(client, headers, db):
    # Add
    created = client.post("/calculations", json={"a": 10, "b": 4, "type": "Sub"}, headers=headers)
    assert created.status_code == 201
    calc = created.json()
    assert calc["result"] == 6
    calc_id = calc["id"]

    # Read
    read = client.get(f"/calculations/{calc_id}", headers=headers)
    assert read.status_code == 200
    assert read.json()["type"] == "Sub"

    # Edit (result is recomputed)
    edited = client.put(f"/calculations/{calc_id}", json={"a": 3, "b": 5, "type": "Multiply"}, headers=headers)
    assert edited.status_code == 200
    assert edited.json()["result"] == 15
    db.expire_all()
    assert db.get(Calculation, calc_id).result == 15  # change really saved

    # Browse
    browse = client.get("/calculations", headers=headers)
    assert browse.status_code == 200
    assert [c["id"] for c in browse.json()] == [calc_id]

    # Delete
    assert client.delete(f"/calculations/{calc_id}", headers=headers).status_code == 204
    assert client.get(f"/calculations/{calc_id}", headers=headers).status_code == 404
    db.expire_all()
    assert db.get(Calculation, calc_id) is None


@pytest.mark.parametrize("calc_type, a, b, expected", [
    ("Add", 2, 3, 5),
    ("sub", 9, 4, 5),
    ("MULTIPLY", 6, 7, 42),
    ("Divide", 9, 2, 4.5),
])
def test_add_each_type(client, headers, calc_type, a, b, expected):
    response = client.post("/calculations", json={"a": a, "b": b, "type": calc_type}, headers=headers)
    assert response.status_code == 201
    assert response.json()["result"] == expected


@pytest.mark.parametrize("body", [
    {"a": 1, "b": 0, "type": "Divide"},
    {"a": 1, "b": 2, "type": "Modulo"},
    {"a": "ten", "b": 2, "type": "Add"},
    {"a": 1, "type": "Add"},
])
def test_add_invalid_data_returns_422(client, headers, body):
    response = client.post("/calculations", json=body, headers=headers)
    assert response.status_code == 422
    assert "detail" in response.json()


def test_edit_with_zero_divisor_returns_422(client, headers):
    calc_id = client.post("/calculations", json={"a": 8, "b": 2, "type": "Divide"}, headers=headers).json()["id"]
    response = client.put(f"/calculations/{calc_id}", json={"a": 8, "b": 0, "type": "Divide"}, headers=headers)
    assert response.status_code == 422


@pytest.mark.parametrize("method, path", [
    ("get", "/calculations/9999"),
    ("put", "/calculations/9999"),
    ("delete", "/calculations/9999"),
])
def test_missing_calculation_returns_404(client, headers, method, path):
    kwargs = {"json": {"a": 1, "b": 2, "type": "Add"}} if method == "put" else {}
    response = getattr(client, method)(path, headers=headers, **kwargs)
    assert response.status_code == 404


def test_users_cannot_see_each_others_calculations(client):
    alice = auth_headers(client, "alice")
    bob = auth_headers(client, "bob")
    alice_calc = client.post("/calculations", json={"a": 1, "b": 1, "type": "Add"}, headers=alice).json()["id"]

    assert client.get("/calculations", headers=bob).json() == []
    assert client.get(f"/calculations/{alice_calc}", headers=bob).status_code == 404
    assert client.delete(f"/calculations/{alice_calc}", headers=bob).status_code == 404
    assert client.get(f"/calculations/{alice_calc}", headers=alice).status_code == 200


@pytest.mark.parametrize("headers", [
    {},
    {"Authorization": "Bearer not-a-real-token"},
])
def test_calculations_require_valid_token(client, headers):
    assert client.get("/calculations", headers=headers).status_code == 401
    assert client.post("/calculations", json={"a": 1, "b": 2, "type": "Add"}, headers=headers).status_code == 401


def test_token_for_deleted_user_rejected(client, db):
    headers = auth_headers(client, "carol")
    from app import crud
    db.delete(crud.get_user_by_username(db, "carol"))
    db.commit()
    assert client.get("/calculations", headers=headers).status_code == 401