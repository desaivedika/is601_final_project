"""Playwright end-to-end tests for the final project feature:
profile update, password change (login -> profile -> change password -> re-login)
and the calculation statistics panel."""

import uuid

import httpx
import pytest
from playwright.sync_api import expect

PASSWORD = "SecurePass123"
NEW_PASSWORD = "NewSecure456"


def create_user(base_url):
    """Register a unique user through the API and return its username."""
    name = "prof_" + uuid.uuid4().hex[:8]
    response = httpx.post(f"{base_url}/users/register", json={
        "username": name, "email": f"{name}@example.com", "password": PASSWORD,
    })
    assert response.status_code == 201
    return name


def login_via_ui(page, base_url, username, password):
    page.goto(f"{base_url}/login")
    page.fill("#email", username)
    page.fill("#password", password)
    page.click("#login-button")


@pytest.fixture
def username(base_url):
    return create_user(base_url)


@pytest.fixture
def profile(page, base_url, username):
    """Log in through the UI, go to the dashboard, then follow the Profile link."""
    login_via_ui(page, base_url, username, PASSWORD)
    expect(page.locator("#welcome")).to_have_text(f"Logged in as {username}")
    page.click("#dashboard-link")
    page.click("#profile-link")
    expect(page.locator("#current-username")).to_have_text(username)
    return page


def fill_password_form(page, current, new, confirm):
    page.fill("#current-password", current)
    page.fill("#new-password", new)
    page.fill("#confirm-new-password", confirm)
    page.click("#change-password-button")


# ---------- Positive: password change flow ----------

def test_full_flow_login_profile_change_password_relogin(profile, base_url, username):
    fill_password_form(profile, PASSWORD, NEW_PASSWORD, NEW_PASSWORD)

    expect(profile.locator("#message")).to_have_text(
        "Password changed successfully. Please log in again with your new password.")
    assert profile.evaluate("localStorage.getItem('access_token')") is None  # logged out

    # The old password no longer works ...
    login_via_ui(profile, base_url, username, PASSWORD)
    expect(profile.locator("#message")).to_have_text("Invalid email or password.")

    # ... and the new one does.
    login_via_ui(profile, base_url, username, NEW_PASSWORD)
    expect(profile.locator("#welcome")).to_have_text(f"Logged in as {username}")


# ---------- Positive: profile update ----------

def test_update_username_and_email_persists(profile, base_url):
    new_name = "renamed_" + uuid.uuid4().hex[:6]
    profile.fill("#username", new_name)
    profile.fill("#email", f"{new_name}@example.com")
    profile.click("#save-profile-button")

    expect(profile.locator("#message")).to_have_text("Profile updated successfully.")
    expect(profile.locator("#current-username")).to_have_text(new_name)

    profile.reload()  # saved in the database, not just on screen
    expect(profile.locator("#current-email")).to_have_text(f"{new_name}@example.com")

    # The dashboard header shows the new username too.
    profile.click("#dashboard-link")
    expect(profile.locator("#current-user")).to_contain_text(f"Logged in as {new_name}")


# ---------- Negative: password change ----------

def test_wrong_current_password_shows_server_error(profile, base_url, username):
    fill_password_form(profile, "WrongPass999", NEW_PASSWORD, NEW_PASSWORD)

    message = profile.locator("#message")
    expect(message).to_have_text("Password change failed: Current password is incorrect")
    expect(message).to_have_class("message error")
    # Still logged in, and the old password still works.
    assert profile.evaluate("localStorage.getItem('access_token')") is not None
    assert httpx.post(f"{base_url}/users/login", json={"username": username, "password": PASSWORD}).status_code == 200


@pytest.mark.parametrize("current, new, confirm, error", [
    ("", NEW_PASSWORD, NEW_PASSWORD, "Please enter your current password."),
    (PASSWORD, "Ab1", "Ab1", "New password must be at least 8 characters."),
    (PASSWORD, "onlyletters", "onlyletters", "New password must contain at least one letter and one number."),
    (PASSWORD, NEW_PASSWORD, "Different789", "New passwords do not match."),
    (PASSWORD, PASSWORD, PASSWORD, "New password must be different from your current password."),
])
def test_invalid_password_input_is_blocked_on_client(profile, current, new, confirm, error):
    requests_sent = []
    profile.on("request", lambda req: requests_sent.append(req) if "/users/me/password" in req.url else None)
    fill_password_form(profile, current, new, confirm)

    expect(profile.locator("#message")).to_have_text(error)
    assert requests_sent == []  # never sent to the server


# ---------- Negative: profile update ----------

def test_invalid_email_is_blocked_on_client(profile):
    profile.fill("#email", "not-an-email")
    profile.click("#save-profile-button")
    expect(profile.locator("#message")).to_have_text("Please enter a valid email address.")


def test_taken_username_shows_server_error(profile, base_url, username):
    other = create_user(base_url)
    profile.fill("#username", other)
    profile.click("#save-profile-button")

    expect(profile.locator("#message")).to_have_text("Profile update failed: Username or email already exists")
    expect(profile.locator("#current-username")).to_have_text(username)  # unchanged


def test_profile_without_login_is_blocked(page, base_url):
    page.goto(f"{base_url}/profile")
    expect(page.locator("#message")).to_have_text("You must be logged in to view this page.")
    expect(page.locator("#app")).to_be_hidden()


# ---------- Extra feature: statistics panel ----------

def test_stats_panel_updates_as_calculations_change(page, base_url, username):
    login_via_ui(page, base_url, username, PASSWORD)
    page.click("#dashboard-link")
    expect(page.locator("#stat-total")).to_have_text("0")
    expect(page.locator("#stat-most-used")).to_have_text("-")

    for count, (a, calc_type, b) in enumerate([("2", "Add", "3"), ("4", "Add", "4"), ("6", "Multiply", "7")], start=1):
        page.fill("#add-a", a)
        page.select_option("#add-type", calc_type)
        page.fill("#add-b", b)
        page.click("#add-button")
        # Wait for this row to appear before typing the next one (the form resets after each add).
        expect(page.locator("#calc-rows tr")).to_have_count(count)

    expect(page.locator("#stat-total")).to_have_text("3")
    expect(page.locator("#stat-most-used")).to_have_text("Add")
    expect(page.locator("#stat-avg-operands")).to_have_text("4 / 4.6667")
    expect(page.locator("#stat-avg-result")).to_have_text("18.3333")
    expect(page.locator("#type-counts")).to_have_text("Add: 2 · Sub: 0 · Multiply: 1 · Divide: 0")

    # Deleting a calculation updates the stats immediately.
    page.locator("#calc-rows .delete-btn").last.click()
    expect(page.locator("#stat-total")).to_have_text("2")