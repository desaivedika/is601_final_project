"""Playwright end-to-end tests for the register and login pages."""

import uuid

import httpx
from playwright.sync_api import expect

PASSWORD = "SecurePass123"


def new_user():
    """Unique user details, so tests never clash with existing data."""
    name = "user_" + uuid.uuid4().hex[:8]
    return {"username": name, "email": f"{name}@example.com", "password": PASSWORD}


def create_user_via_api(base_url, user):
    response = httpx.post(f"{base_url}/users/register", json=user)
    assert response.status_code == 201


def fill_register_form(page, username, email, password, confirm):
    page.fill("#username", username)
    page.fill("#email", email)
    page.fill("#password", password)
    page.fill("#confirm-password", confirm)
    page.click("#register-button")


# ---------- Registration ----------

def test_register_with_valid_data_shows_success(page, base_url):
    user = new_user()
    page.goto(f"{base_url}/register")
    fill_register_form(page, user["username"], user["email"], PASSWORD, PASSWORD)

    message = page.locator("#message")
    expect(message).to_have_text("Registration successful! You can now log in.")
    expect(message).to_have_class("message success")


def test_register_with_short_password_shows_error(page, base_url):
    requests_sent = []
    page.on("request", lambda req: requests_sent.append(req.url) if "/users/register" in req.url else None)
    user = new_user()
    page.goto(f"{base_url}/register")
    fill_register_form(page, user["username"], user["email"], "Ab1", "Ab1")

    message = page.locator("#message")
    expect(message).to_have_text("Password must be at least 8 characters.")
    expect(message).to_have_class("message error")
    assert requests_sent == []  # blocked on the client, never sent to the server


def test_register_with_invalid_email_shows_error(page, base_url):
    page.goto(f"{base_url}/register")
    fill_register_form(page, "validname", "not-an-email", PASSWORD, PASSWORD)
    expect(page.locator("#message")).to_have_text("Please enter a valid email address.")


def test_register_with_mismatched_passwords_shows_error(page, base_url):
    user = new_user()
    page.goto(f"{base_url}/register")
    fill_register_form(page, user["username"], user["email"], PASSWORD, "Different123")
    expect(page.locator("#message")).to_have_text("Passwords do not match.")


def test_register_duplicate_user_shows_server_error(page, base_url):
    user = new_user()
    create_user_via_api(base_url, user)
    page.goto(f"{base_url}/register")
    fill_register_form(page, user["username"], user["email"], PASSWORD, PASSWORD)

    message = page.locator("#message")
    expect(message).to_have_text("Registration failed: Username or email already exists")
    expect(message).to_have_class("message error")


# ---------- Login ----------

def test_login_with_correct_credentials_stores_token(page, base_url):
    user = new_user()
    create_user_via_api(base_url, user)
    page.goto(f"{base_url}/login")
    page.fill("#email", user["email"])
    page.fill("#password", PASSWORD)
    page.click("#login-button")

    expect(page.locator("#message")).to_have_text(f"Login successful! Welcome, {user['username']}.")
    # The token is used for an authenticated request to /users/me.
    expect(page.locator("#welcome")).to_have_text(f"Logged in as {user['username']}")
    token = page.evaluate("localStorage.getItem('access_token')")
    assert token and token.count(".") == 2  # a JWT has three parts


def test_login_with_wrong_password_shows_invalid_credentials(page, base_url):
    user = new_user()
    create_user_via_api(base_url, user)
    page.goto(f"{base_url}/login")

    with page.expect_response("**/users/login") as response_info:
        page.fill("#email", user["email"])
        page.fill("#password", "WrongPass999")
        page.click("#login-button")
    assert response_info.value.status == 401

    message = page.locator("#message")
    expect(message).to_have_text("Invalid email or password.")
    expect(message).to_have_class("message error")
    assert page.evaluate("localStorage.getItem('access_token')") is None


def test_login_with_empty_fields_shows_error(page, base_url):
    page.goto(f"{base_url}/login")
    page.click("#login-button")
    expect(page.locator("#message")).to_have_text("Please enter your email and password.")


def test_logout_removes_token(page, base_url):
    user = new_user()
    create_user_via_api(base_url, user)
    page.goto(f"{base_url}/login")
    page.fill("#email", user["username"])
    page.fill("#password", PASSWORD)
    page.click("#login-button")
    expect(page.locator("#welcome")).to_have_text(f"Logged in as {user['username']}")

    page.click("#logout-button")
    expect(page.locator("#message")).to_have_text("You have been logged out.")
    assert page.evaluate("localStorage.getItem('access_token')") is None