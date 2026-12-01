"""Integration tests for the HTML pages and the /users/me route."""


def test_register_page_is_served(client):
    response = client.get("/register")
    assert response.status_code == 200
    assert 'id="register-form"' in response.text


def test_login_page_is_served(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert 'id="login-form"' in response.text


def test_me_returns_current_user(client):
    client.post("/users/register", json={
        "username": "alice", "email": "alice@example.com", "password": "SecurePass123",
    })
    token = client.post("/users/login", json={"username": "alice", "password": "SecurePass123"}).json()["access_token"]

    response = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert "password_hash" not in response.json()


def test_me_without_token_returns_401(client):
    assert client.get("/users/me").status_code == 401



def test_dashboard_page_is_served(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert 'id="add-form"' in response.text