"""Playwright end-to-end tests for the calculations dashboard (BREAD)."""

import uuid

import httpx
import pytest
from playwright.sync_api import expect

PASSWORD = "SecurePass123"


def create_user(base_url):
    """Register a unique user through the API and return (username, token)."""
    name = "calc_" + uuid.uuid4().hex[:8]
    httpx.post(f"{base_url}/users/register", json={
        "username": name, "email": f"{name}@example.com", "password": PASSWORD,
    })
    token = httpx.post(f"{base_url}/users/login", json={"username": name, "password": PASSWORD}).json()["access_token"]
    return name, token


def create_calc_via_api(base_url, token, a, b, calc_type):
    response = httpx.post(
        f"{base_url}/calculations",
        json={"a": a, "b": b, "type": calc_type},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def user(base_url):
    return create_user(base_url)


@pytest.fixture
def dashboard(page, base_url, user):
    """Log in through the login page, then open the dashboard."""
    username, _ = user
    page.goto(f"{base_url}/login")
    page.fill("#email", username)
    page.fill("#password", PASSWORD)
    page.click("#login-button")
    expect(page.locator("#welcome")).to_have_text(f"Logged in as {username}")
    page.click("#dashboard-link")
    expect(page.locator("#current-user")).to_contain_text(f"Logged in as {username}")
    return page


def add_calculation(page, a, calc_type, b):
    page.fill("#add-a", a)
    page.select_option("#add-type", calc_type)
    page.fill("#add-b", b)
    page.click("#add-button")


# ---------- Positive scenarios ----------

def test_add_calculation_shows_result_in_table(dashboard):
    add_calculation(dashboard, "10", "Sub", "4")

    expect(dashboard.locator("#message")).to_have_text("Calculation added: 10 - 4 = 6")
    row = dashboard.locator("#calc-rows tr").first
    expect(row.locator(".cell-type")).to_have_text("Sub (-)")
    expect(row.locator(".cell-result")).to_have_text("6")


def test_browse_shows_only_my_calculations(page, base_url, user):
    username, token = user
    my_id = create_calc_via_api(base_url, token, 2, 3, "Add")
    _, other_token = create_user(base_url)
    other_id = create_calc_via_api(base_url, other_token, 7, 7, "Multiply")

    page.goto(f"{base_url}/login")
    page.evaluate(f"localStorage.setItem('access_token', '{token}')")
    page.goto(f"{base_url}/dashboard")

    expect(page.locator(f"#calc-row-{my_id}")).to_be_visible()
    expect(page.locator(f"#calc-row-{other_id}")).to_have_count(0)
    expect(page.locator("#calc-rows tr")).to_have_count(1)


def test_read_calculation_details(dashboard):
    add_calculation(dashboard, "6", "Multiply", "7")
    expect(dashboard.locator("#message")).to_contain_text("Calculation added")

    dashboard.locator("#calc-rows .view-btn").first.click()
    expect(dashboard.locator("#details")).to_be_visible()
    expect(dashboard.locator("#detail-a")).to_have_text("6")
    expect(dashboard.locator("#detail-type")).to_have_text("Multiply")
    expect(dashboard.locator("#detail-b")).to_have_text("7")
    expect(dashboard.locator("#detail-result")).to_have_text("42")


def test_read_calculation_by_id(dashboard, base_url, user):
    _, token = user
    calc_id = create_calc_via_api(base_url, token, 9, 3, "Divide")
    dashboard.fill("#find-id", str(calc_id))
    dashboard.click("#find-button")
    expect(dashboard.locator("#detail-id")).to_have_text(str(calc_id))
    expect(dashboard.locator("#detail-result")).to_have_text("3")


def test_edit_calculation_persists(dashboard, base_url, user):
    _, token = user
    add_calculation(dashboard, "10", "Sub", "4")
    expect(dashboard.locator("#message")).to_contain_text("Calculation added")
    calc_id = dashboard.locator("#calc-rows .edit-btn").first.get_attribute("data-id")

    dashboard.locator("#calc-rows .edit-btn").first.click()
    expect(dashboard.locator("#edit-card")).to_be_visible()
    expect(dashboard.locator("#edit-a")).to_have_value("10")
    dashboard.fill("#edit-a", "3")
    dashboard.select_option("#edit-type", "Multiply")
    dashboard.fill("#edit-b", "5")
    dashboard.click("#save-button")

    expect(dashboard.locator("#message")).to_have_text(f"Calculation {calc_id} updated: result is now 15")
    expect(dashboard.locator(f"#calc-row-{calc_id} .cell-result")).to_have_text("15")

    # The change is saved in the database: it survives a reload and the API agrees.
    dashboard.reload()
    expect(dashboard.locator(f"#calc-row-{calc_id} .cell-result")).to_have_text("15")
    saved = httpx.get(f"{base_url}/calculations/{calc_id}", headers={"Authorization": f"Bearer {token}"}).json()
    assert saved["type"] == "Multiply" and saved["result"] == 15


def test_delete_calculation_keeps_other_data(dashboard, base_url, user):
    _, token = user
    keep_id = create_calc_via_api(base_url, token, 1, 1, "Add")
    delete_id = create_calc_via_api(base_url, token, 2, 2, "Add")
    dashboard.reload()
    expect(dashboard.locator("#calc-rows tr")).to_have_count(2)

    dashboard.click(f"#calc-row-{delete_id} .delete-btn")

    expect(dashboard.locator("#message")).to_have_text(f"Calculation {delete_id} deleted.")
    expect(dashboard.locator(f"#calc-row-{delete_id}")).to_have_count(0)
    expect(dashboard.locator(f"#calc-row-{keep_id}")).to_be_visible()
    headers = {"Authorization": f"Bearer {token}"}
    assert httpx.get(f"{base_url}/calculations/{delete_id}", headers=headers).status_code == 404
    assert httpx.get(f"{base_url}/calculations/{keep_id}", headers=headers).status_code == 200


# ---------- Negative scenarios ----------

@pytest.mark.parametrize("a, calc_type, b, error", [
    ("abc", "Add", "2", "Both inputs must be valid numbers."),
    ("5", "Add", "", "Both inputs must be valid numbers."),
    ("5", "", "2", "Please choose a valid operation."),
    ("8", "Divide", "0", "Cannot divide by zero."),
])
def test_add_with_invalid_input_shows_error(dashboard, a, calc_type, b, error):
    requests_sent = []
    dashboard.on("request", lambda req: requests_sent.append(req) if req.method == "POST" else None)
    add_calculation(dashboard, a, calc_type, b)

    message = dashboard.locator("#message")
    expect(message).to_have_text(error)
    expect(message).to_have_class("message error")
    assert requests_sent == []  # blocked on the client
    expect(dashboard.locator("#empty-state")).to_be_visible()


def test_edit_with_invalid_input_shows_error(dashboard):
    add_calculation(dashboard, "8", "Divide", "2")
    expect(dashboard.locator("#message")).to_contain_text("Calculation added")
    dashboard.locator("#calc-rows .edit-btn").first.click()
    dashboard.fill("#edit-b", "0")
    dashboard.click("#save-button")

    expect(dashboard.locator("#message")).to_have_text("Cannot divide by zero.")
    expect(dashboard.locator("#calc-rows .cell-result").first).to_have_text("4")  # unchanged


def test_read_missing_calculation_shows_server_error(dashboard):
    dashboard.fill("#find-id", "999999")
    dashboard.click("#find-button")
    expect(dashboard.locator("#message")).to_have_text("Calculation not found")
    expect(dashboard.locator("#details")).to_be_hidden()


def test_cannot_read_another_users_calculation(dashboard, base_url):
    _, other_token = create_user(base_url)
    other_id = create_calc_via_api(base_url, other_token, 5, 5, "Add")
    dashboard.fill("#find-id", str(other_id))
    dashboard.click("#find-button")
    expect(dashboard.locator("#message")).to_have_text("Calculation not found")


def test_dashboard_without_login_is_blocked(page, base_url):
    page.goto(f"{base_url}/dashboard")
    expect(page.locator("#message")).to_have_text("You must be logged in to view this page.")
    expect(page.locator("#login-prompt")).to_be_visible()
    expect(page.locator("#app")).to_be_hidden()


def test_dashboard_with_invalid_token_is_unauthorized(page, base_url):
    page.goto(f"{base_url}/login")
    page.evaluate("localStorage.setItem('access_token', 'not-a-real-token')")
    page.goto(f"{base_url}/dashboard")

    expect(page.locator("#message")).to_have_text("Your session has expired. Please log in again.")
    expect(page.locator("#app")).to_be_hidden()
    assert page.evaluate("localStorage.getItem('access_token')") is None