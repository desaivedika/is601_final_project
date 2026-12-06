# FastAPI Calculator: Final Project

A full-stack FastAPI application where users register, log in with JWT authentication, and manage their own calculations through a web dashboard with full **BREAD** (Browse, Read, Edit, Add, Delete).

**Final project feature:** user profile and password change.
**Extra feature:** a usage statistics report on the dashboard.

Everything is backed by PostgreSQL (SQLAlchemy), validated with Pydantic, tested with unit, integration and Playwright end-to-end tests, and deployed to Docker Hub by GitHub Actions.

**Docker Hub repository:** https://hub.docker.com/r/desaiveds/is601_final_project

---

## Final Project Feature: User Profile & Password Change

| What | How |
|---|---|
| **Profile page** (`/profile`) | Shows the current username and email, with forms to update them and to change the password. Linked from the dashboard header. |
| **Update profile** (`PATCH /users/me`) | A partial update: send `username` and/or `email`. Validated by the `UserUpdate` schema. A username or email that is already taken returns 400. |
| **Change password** (`POST /users/me/password`) | Send `current_password`, `new_password` and `confirm_new_password`. The current password is verified against the stored bcrypt hash; the new one is **hashed with bcrypt** before saving. A wrong current password returns 400. |
| **Validation** (`PasswordChange` schema) | The new password must be at least 8 characters with a letter and a number, must match its confirmation, and must differ from the current password (422 otherwise). |
| **Client-side checks** | The same rules run in the browser, so invalid input is blocked before any request is sent. |
| **Re-login flow** | After a successful password change, the page removes the JWT and asks the user to log in again. Only the new password works from then on. |

No database schema change was needed: the feature updates the existing `users` columns (`username`, `email`, `password_hash`), so **no Alembic migration is required**. Tables are created automatically on startup with `Base.metadata.create_all`.

## Extra Feature: Usage Statistics Report

`GET /calculations/stats` returns a summary of the logged-in user's calculations:
- the total
- a count per operation type
- the average of A, of B and of the result
- the most used operation

The logic lives in `app/stats.py` as a pure function, so it can be unit tested without a database. A **"Your stats"** panel on the dashboard shows these numbers and refreshes after every add, edit or delete.

## All Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/users/register` | – | Register (password hashed with bcrypt; duplicates return 400) |
| POST | `/users/login` | – | Verify the password and return a JWT (401 if invalid) |
| GET | `/users/me` | JWT | The current user |
| PATCH | `/users/me` | JWT | **Update username/email** |
| POST | `/users/me/password` | JWT | **Change password** |
| GET | `/calculations` | JWT | **Browse** your calculations |
| GET | `/calculations/{id}` | JWT | **Read** one calculation (404 if missing or not yours) |
| PUT | `/calculations/{id}` | JWT | **Edit** (result recomputed) |
| POST | `/calculations` | JWT | **Add** (Add, Sub, Multiply or Divide) |
| DELETE | `/calculations/{id}` | JWT | **Delete** (204) |
| GET | `/calculations/stats` | JWT | **Usage statistics** |

Interactive API docs: http://localhost:8000/docs (click **Authorize** and paste a token from `/users/login`).

## Front-End Pages

| Page | Purpose |
|---|---|
| `/register` | Create an account (client-side email and password checks) |
| `/login` | Log in; the JWT is stored in `localStorage` |
| `/dashboard` | Calculation BREAD and the **Your stats** panel |
| `/profile` | **Update username/email and change password** |

## Security

- Passwords are stored only as **salted bcrypt hashes**, at registration and on every password change.
- **JWT** (HS256, 30-minute expiry) protects every user and calculation route. The signing key comes from the `JWT_SECRET_KEY` environment variable.
- Changing the password requires the **current password**, and the new one must pass strength rules.
- Users can only see and change **their own** calculations: another user's calculation returns 404.
- **Pydantic** validates every request body; the front-end mirrors the rules for fast feedback.
- Responses never include the password hash.
- The Docker image runs as a non-root user and is scanned with **Trivy** in CI.

## Running the Application

1. Clone the repository and install the dependencies:
   ~~~bash
   git clone https://github.com/desaivedika/is601_final_project.git
   cd is601_final_project
   python -m venv venv
   source venv/Scripts/activate     # Windows (Git Bash)
   # source venv/bin/activate       # macOS / Linux
   pip install -r requirements.txt -r requirements-dev.txt
   ~~~
2. Start PostgreSQL and the app:
   ~~~bash
   docker compose up -d db
   uvicorn main:app --reload
   ~~~
   Or run the whole stack (app, PostgreSQL, pgAdmin) in Docker: `docker compose up --build`
3. Open http://localhost:8000/register to create an account, then:
   - log in at `/login`
   - manage calculations at `/dashboard`
   - update your profile or password at `/profile`

## Running Tests Locally

Start PostgreSQL first: `docker compose up -d db`

~~~bash
# One-time: download the Chromium browser for Playwright
python -m playwright install chromium

# Unit tests (no database needed)
pytest tests/unit

# Integration tests (real PostgreSQL), with coverage
pytest tests/unit tests/integration --cov=app --cov=main --cov-report=term-missing

# Playwright E2E tests (they start their own server automatically)
pytest tests/e2e -v

# Everything
pytest
~~~

> **Warning:** the integration tests empty the `users` and `calculations` tables in the database named by `DATABASE_URL`.

### Test Suite Overview

| Level | Final-project tests | What they check |
|---|---|---|
| Unit | `tests/unit/test_profile_logic.py`, `tests/unit/test_stats.py` | The profile and password schemas; the password-change logic (hashing, a wrong current password changes nothing); the statistics calculations |
| Integration | `tests/integration/test_profile_routes.py` | Profile and password changes are saved in PostgreSQL; only the new password logs in; duplicates (400), invalid data (422) and missing tokens (401); stats per user |
| E2E | `tests/e2e/test_profile_e2e.py` | The full **login → profile → change password → re-login** flow (the old password is rejected); profile updates persist; client-side and server-side errors; unauthorized access; the stats panel updating live |

The project has **212 tests** in total (unit + integration + E2E), with 100% coverage on unit and integration tests.

## Docker Hub
~~~bash
docker pull desaiveds/is601_final_project:latest
docker run -p 8000:8000 -e DATABASE_URL=<your-postgres-url> -e JWT_SECRET_KEY=<a-long-secret> desaiveds/is601_final_project:latest
~~~

## CI/CD Pipeline

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`:
1. **test:** starts a PostgreSQL 16 service, then runs the unit and integration tests (fails below 90% coverage) and all Playwright E2E tests against a live FastAPI server.
2. **security:** builds the Docker image and scans it with Trivy (fails on HIGH/CRITICAL issues).
3. **deploy:** if everything passes on `main`, it pushes `desaiveds/is601_final_project:latest` and `:<commit-sha>` to Docker Hub, using the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

## Project Structure
~~~
app/
├── auth.py                 # JWT creation/verification, get_current_user dependency
├── calculation_factory.py  # Factory pattern for calculation types
├── crud.py                 # Database operations (users, profile, password, calculations)
├── stats.py                # Usage statistics logic (extra feature)
├── models/                 # SQLAlchemy User and Calculation models
├── schemas/                # Pydantic schemas (UserUpdate, PasswordChange, CalculationStats, ...)
├── routes/                 # users.py (auth + profile), calculations.py (BREAD + stats)
└── security.py             # bcrypt hashing
templates/                  # register, login, dashboard, profile pages
tests/                      # unit/, integration/, e2e/
~~~

## Reflection
See [REFLECTION.md](REFLECTION.md).

## Course History
- **Module 14:** Calculation BREAD dashboard with Playwright tests
- **Module 13:** JWT register/login pages
- **Module 12:** User and calculation API routes
- **Module 11:** Calculation model and the Factory pattern
- **Module 10:** User model with bcrypt

## Screenshots

| | |
|---|---|
| **GitHub Actions: all jobs passed** ![CI](docs/screenshots/01-github-actions-success.png) | **Docker Hub image** ![Docker Hub](docs/screenshots/02-docker-hub.png) |
| **All 212 tests passing** ![Tests](docs/screenshots/03-all-tests-212-passed.png) | **36 Playwright E2E tests passing** ![E2E](docs/screenshots/04-e2e-tests-36-passed.png) |
| **Register** ![Register](docs/screenshots/05-register.png) | **Login** ![Login](docs/screenshots/06-login.png) |
| **Dashboard with BREAD and "Your stats"** ![Dashboard](docs/screenshots/07-dashboard-with-stats.png) | **Profile page** ![Profile](docs/screenshots/08-profile-page.png) |
| **Changing the password** ![Change password](docs/screenshots/09-change-password-form.png) | **Password changed, asked to log in again** ![Re-login](docs/screenshots/10-password-changed-relogin-prompt.png) |
