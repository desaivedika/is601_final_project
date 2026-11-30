# FastAPI Calculator: JWT Login/Registration with Playwright E2E

A FastAPI application with JWT-based user registration and login, front-end **register** and **login** pages with client-side validation, and **Playwright end-to-end tests**. Every push to `main` runs the unit, integration and E2E tests in GitHub Actions against PostgreSQL, scans the Docker image with Trivy, and pushes it to Docker Hub.

**Docker Hub repository:** https://hub.docker.com/r/desaiveds/module13_is601

## What's New in Module 13

- **Front-end pages:**
  - `/register` (`templates/register.html`): username, email, password and confirm password. Client-side checks: email format, at least 8 characters with a letter and a number, and matching passwords. It shows a success message on 201, or the server's error, such as a duplicate user (400).
  - `/login` (`templates/login.html`): email (or username) and password. On success, the JWT is stored in `localStorage` and used for an authenticated request to `GET /users/me`, which shows "Logged in as …". A wrong password returns 401 and the page shows "Invalid email or password." A **Log out** button removes the token.
- **`GET /users/me`:** returns the logged-in user from the Bearer token, or 401.
- **Playwright E2E tests** (`tests/e2e/`): a real uvicorn server plus headless Chromium.
  - Positive: valid registration shows success; correct login stores the token.
  - Negative: short password, invalid email, mismatched passwords, duplicate user, wrong password (401) and empty login fields, each with a UI error.

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/users/register` | Validates with Pydantic, rejects duplicates (400), hashes the password with bcrypt, stores the user (201) |
| POST | `/users/login` | Verifies the hashed password and returns a JWT, or 401 Unauthorized |
| GET | `/users/me` | The current user (requires `Authorization: Bearer <token>`) |
| GET/POST/PUT/DELETE | `/calculations...` | Calculation BREAD routes from Module 12 (require a token) |

## Running the Front-End

1. Create a virtual environment and install the dependencies:
   ~~~bash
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
   Or run the whole stack in Docker: `docker compose up --build`
3. Open http://localhost:8000/register to create an account, then http://localhost:8000/login to log in. The API docs are at http://localhost:8000/docs.

## Running the Tests

Start PostgreSQL first: `docker compose up -d db`

~~~bash
# One-time: download the Chromium browser for Playwright
python -m playwright install chromium

# Playwright E2E tests (they start their own server automatically)
pytest tests/e2e -v

# Unit and integration tests, with coverage
pytest tests/unit tests/integration --cov=app --cov=main --cov-report=term-missing

# Everything
pytest
~~~

> **Warning:** the integration tests empty the `users` and `calculations` tables in the database named by `DATABASE_URL`.

## Running from Docker Hub
~~~bash
docker pull desaiveds/module13_is601:latest
docker run -p 8000:8000 desaiveds/module13_is601:latest
~~~
(Registration and login need PostgreSQL; use `docker compose up` for the full stack.)

## CI/CD Pipeline

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`:
1. **test:** starts a PostgreSQL 16 service container, installs Playwright's Chromium, and runs the unit and integration tests (fails below 90% coverage). It then runs the Playwright E2E tests, which start the FastAPI server against that database.
2. **security:** builds the Docker image and scans it with Trivy.
3. **deploy:** if everything passes on `main`, it pushes `desaiveds/module13_is601:latest` and `:<commit-sha>` to Docker Hub, using the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

## Previous Modules
- **Module 12:** User and calculation routes (BREAD) with JWT, plus integration tests
- **Module 11:** Calculation model, Pydantic validation, Factory pattern
- **Module 10:** User model with bcrypt password hashing
