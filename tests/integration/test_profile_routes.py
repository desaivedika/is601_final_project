"""Integration tests for the profile, password-change and stats routes (real PostgreSQL)."""

import pytest

from app import crud

PASSWORD = "SecurePass123"


def register_and_login(client, username="alice"):
    """Register a user, log in, and return an Authorization header."""
    client.post("/users/register", json={
        "username": username, "email": f"{username}@example.com", "password": PASSWORD,
    })
    token = client.post("/users/login", json={"username": username, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def headers(client):
    return register_and_login(client)


# ---------- PATCH /users/me ----------

def test_update_username_and_email_saved_in_db(client, headers, db):
    response = client.patch("/users/me", json={"username": "alice_new", "email": "new@example.com"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == "alice_new"

    db.expire_all()
    stored = crud.get_user_by_username(db, "alice_new")
    assert stored is not None and stored.email == "new@example.com"
    assert crud.get_user_by_username(db, "alice") is None


def test_partial_update_keeps_other_field(client, headers):
    response = client.patch("/users/me", json={"email": "only-email@example.com"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert response.json()["email"] == "only-email@example.com"


def test_login_works_with_new_username(client, headers):
    client.patch("/users/me", json={"username": "renamed"}, headers=headers)
    response = client.post("/users/login", json={"username": "renamed", "password": PASSWORD})
    assert response.status_code == 200


@pytest.mark.parametrize("field, value", [("username", "bob"), ("email", "bob@example.com")])
def test_update_to_taken_value_returns_400(client, headers, field, value):
    register_and_login(client, "bob")
    response = client.patch("/users/me", json={field: value}, headers=headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "Username or email already exists"


@pytest.mark.parametrize("body", [{}, {"username": "x"}, {"email": "not-an-email"}])
def test_invalid_profile_update_returns_422(client, headers, body):
    assert client.patch("/users/me", json=body, headers=headers).status_code == 422


def test_profile_update_requires_token(client):
    assert client.patch("/users/me", json={"username": "hacker"}).status_code == 401


# ---------- POST /users/me/password ----------

def change(client, headers, current, new, confirm=None):
    return client.post("/users/me/password", headers=headers, json={
        "current_password": current, "new_password": new, "confirm_new_password": confirm or new,
    })


def test_change_password_updates_hash_in_db(client, headers, db):
    old_hash = crud.get_user_by_username(db, "alice").password_hash

    response = change(client, headers, PASSWORD, "NewSecure456")
    assert response.status_code == 200
    assert response.json() == {"message": "Password updated successfully"}

    db.expire_all()
    user = crud.get_user_by_username(db, "alice")
    assert user.password_hash != old_hash
    assert user.check_password("NewSecure456")


def test_after_password_change_only_new_password_logs_in(client, headers):
    change(client, headers, PASSWORD, "NewSecure456")
    assert client.post("/users/login", json={"username": "alice", "password": PASSWORD}).status_code == 401
    assert client.post("/users/login", json={"username": "alice", "password": "NewSecure456"}).status_code == 200


def test_wrong_current_password_returns_400_and_keeps_old_password(client, headers):
    response = change(client, headers, "WrongPass999", "NewSecure456")
    assert response.status_code == 400
    assert response.json()["detail"] == "Current password is incorrect"
    assert client.post("/users/login", json={"username": "alice", "password": PASSWORD}).status_code == 200


@pytest.mark.parametrize("new, confirm", [
    ("short1", "short1"),               # too short
    ("NewSecure456", "Different789"),   # confirmation mismatch
    (PASSWORD, PASSWORD),               # same as current
])
def test_invalid_new_password_returns_422(client, headers, new, confirm):
    assert change(client, headers, PASSWORD, new, confirm).status_code == 422


def test_password_change_requires_token(client):
    response = client.post("/users/me/password", json={
        "current_password": PASSWORD, "new_password": "NewSecure456", "confirm_new_password": "NewSecure456",
    })
    assert response.status_code == 401


# ---------- GET /calculations/stats ----------

def test_stats_for_new_user_are_empty(client, headers):
    response = client.get("/calculations/stats", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["most_used_type"] is None


def test_stats_summarize_only_my_calculations(client, headers):
    for a, b, calc_type in [(2, 3, "Add"), (4, 4, "Add"), (6, 7, "Multiply")]:
        client.post("/calculations", json={"a": a, "b": b, "type": calc_type}, headers=headers)
    other = register_and_login(client, "bob")
    client.post("/calculations", json={"a": 100, "b": 100, "type": "Divide"}, headers=other)

    stats = client.get("/calculations/stats", headers=headers).json()
    assert stats["total"] == 3
    assert stats["count_by_type"] == {"Add": 2, "Sub": 0, "Multiply": 1, "Divide": 0}
    assert stats["most_used_type"] == "Add"
    assert stats["average_a"] == 4
    assert stats["average_result"] == pytest.approx((5 + 8 + 42) / 3, abs=1e-4)


def test_stats_update_after_delete(client, headers):
    calc_id = client.post("/calculations", json={"a": 1, "b": 1, "type": "Add"}, headers=headers).json()["id"]
    client.delete(f"/calculations/{calc_id}", headers=headers)
    assert client.get("/calculations/stats", headers=headers).json()["total"] == 0


def test_stats_require_token(client):
    assert client.get("/calculations/stats").status_code == 401



def test_profile_page_is_served(client):
    response = client.get("/profile")
    assert response.status_code == 200
    assert 'id="password-form"' in response.text