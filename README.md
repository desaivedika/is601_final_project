# FastAPI Calculator: Complete BREAD for Calculations

A FastAPI application where logged-in users manage their own calculations through a web dashboard with full **BREAD** (Browse, Read, Edit, Add, Delete). It has JWT authentication, client-side validation, PostgreSQL, Playwright end-to-end tests, and a GitHub Actions pipeline that tests, scans and deploys the Docker image to Docker Hub.

**Docker Hub repository:** https://hub.docker.com/r/desaiveds/module14_is601

## BREAD Endpoints (all require `Authorization: Bearer <token>`)

| Operation | Method | Path | Result |
|---|---|---|---|
| **Browse** | GET | `/calculations` | All calculations belonging to the logged-in user |
| **Read** | GET | `/calculations/{id}` | One calculation (404 if missing or owned by another user) |
| **Edit** | PUT | `/calculations/{id}` | Updates `a`, `b` and `type`; the result is recomputed and saved |
| **Add** | POST | `/calculations` | Creates a calculation from operands and an operation (201) |
| **Delete** | DELETE | `/calculations/{id}` | Removes it (204); other calculations are untouched |

Request body for Add/Edit: `{"a": 10, "b": 4, "type": "Sub"}`. The type can be Add, Sub, Multiply or Divide. Invalid data (non-numbers, an unknown type, dividing by zero) returns 422.

Auth endpoints: `POST /users/register`, `POST /users/login` (returns a JWT), `GET /users/me`.

## Front-End

| Page | Purpose |
|---|---|
| `/register` | Create an account (client-side email and password checks) |
| `/login` | Log in; the JWT is stored in `localStorage` |
| `/dashboard` | BREAD for calculations |

The dashboard has:
- **Add** form: two numbers and an operation
- **Browse** table: your calculations, each with **View**, **Edit** and **Delete** buttons
- **Find a calculation** by ID (**Read**)
- **Edit** form: pre-filled, and saves with PUT

Client-side validation checks that both inputs are numbers, that a valid operation is chosen, and that there's no division by zero. Without a valid token, the dashboard asks you to log in.

## Running the Application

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
3. Open http://localhost:8000/register, create an account, log in at http://localhost:8000/login, then click **Go to my calculations** (or open http://localhost:8000/dashboard). The API docs are at http://localhost:8000/docs.

## Running Tests Locally

Start PostgreSQL first: `docker compose up -d db`

~~~bash
# One-time: download the Chromium browser for Playwright
python -m playwright install chromium

# Unit and integration tests, with coverage
pytest tests/unit tests/integration --cov=app --cov=main --cov-report=term-missing

# Playwright E2E tests: login/registration and calculation BREAD
# (they start their own server automatically)
pytest tests/e2e -v

# Everything
pytest
~~~

> **Warning:** the integration tests empty the `users` and `calculations` tables in the database named by `DATABASE_URL`.

**E2E coverage** (`tests/e2e/test_calculations_e2e.py`):
- Positive:
  - add shows the correct result
  - browse shows only your own calculations
  - read works from the table and by ID
  - edit persists after a reload and in the database
  - delete removes only the chosen calculation
- Negative:
  - invalid inputs (text, empty, no operation, divide by zero) are blocked
  - an invalid edit is rejected
  - a missing calculation shows "not found"
  - another user's calculation is hidden
  - no login, or an invalid token, means unauthorized

## Running from Docker Hub
~~~bash
docker pull desaiveds/module14_is601:latest
docker run -p 8000:8000 desaiveds/module14_is601:latest
~~~
(The app needs PostgreSQL; use `docker compose up` for the full stack.)

## CI/CD Pipeline

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`:
1. **test:** starts a PostgreSQL 16 service, then runs the unit and integration tests (fails below 90% coverage) and all Playwright E2E tests against a live FastAPI server.
2. **security:** builds the Docker image and scans it with Trivy.
3. **deploy:** if everything passes on `main`, it pushes `desaiveds/module14_is601:latest` and `:<commit-sha>` to Docker Hub, using the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

## Previous Modules
- **Module 13:** JWT register/login pages with client-side validation and Playwright tests
- **Module 12:** User and calculation API routes with integration tests
- **Module 11:** Calculation model, Pydantic validation, Factory pattern
- **Module 10:** User model with bcrypt password hashing
