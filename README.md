# FastAPI Calculator: User & Calculation Routes

A FastAPI application with user registration and login (bcrypt-hashed passwords and JWT tokens), plus full **BREAD** routes for calculations stored in PostgreSQL. Integration tests run against a real PostgreSQL database in GitHub Actions. The Docker image is scanned with Trivy and pushed to Docker Hub.

**Docker Hub repository:** https://hub.docker.com/r/desaiveds/module12_is601

## Endpoints (Module 12)

### Users
| Method | Path | Description |
|---|---|---|
| POST | `/users/register` | Register (password is hashed with bcrypt). Returns 201, or 400 if the username or email is taken. |
| POST | `/users/login` | Verify the password against the stored hash. Returns a JWT `access_token`, or 401. |
| GET | `/users/{id}` | Public user details (never the password hash). |

### Calculations (BREAD; all require `Authorization: Bearer <token>`)
| | Method | Path | Description |
|---|---|---|---|
| **B**rowse | GET | `/calculations` | List the logged-in user's calculations |
| **R**ead | GET | `/calculations/{id}` | One calculation (404 if missing or owned by another user) |
| **E**dit | PUT | `/calculations/{id}` | Replace `a`, `b`, `type`; result is recomputed |
| **A**dd | POST | `/calculations` | Create a calculation (201) |
| **D**elete | DELETE | `/calculations/{id}` | Remove it (204) |

Request body for Add/Edit: `{"a": 10, "b": 4, "type": "Sub"}`. The type can be Add, Sub, Multiply or Divide, in any letter case. Invalid data, such as dividing by zero, an unknown type or a non-number, returns **422**.

## Project Structure
~~~
app/
├── auth.py                 # JWT create/verify + get_current_user dependency
├── config.py               # Settings (DATABASE_URL, JWT settings)
├── crud.py                 # Database operations
├── calculation_factory.py  # Factory pattern for operations
├── models/                 # SQLAlchemy User and Calculation models
├── schemas/                # Pydantic schemas (UserCreate, UserLogin, Token, CalculationCreate, ...)
└── routes/
    ├── users.py            # /users/register, /users/login
    └── calculations.py     # /calculations BREAD
tests/
├── unit/                   # No database needed
└── integration/            # Real PostgreSQL (user + calculation routes)
~~~

## Running Integration Tests Locally

1. Create a virtual environment and install the dependencies:
   ~~~bash
   python -m venv venv
   source venv/Scripts/activate     # Windows (Git Bash)
   # source venv/bin/activate       # macOS / Linux
   pip install -r requirements.txt
   ~~~
2. Start PostgreSQL:
   ~~~bash
   docker compose up -d db
   ~~~
3. Run the tests:
   ~~~bash
   pytest                                          # everything, with coverage
   pytest tests/integration                        # integration tests only
   pytest tests/integration/test_user_routes.py    # register / login
   pytest tests/integration/test_calculation_routes.py   # calculation BREAD
   ~~~
   Tests connect using `DATABASE_URL`, which defaults to `postgresql+psycopg://postgres:postgres@localhost:5432/fastapi_db`.

   > **Warning:** integration tests empty the `users` and `calculations` tables.
4. Stop the database: `docker compose down`

## Manual Testing with OpenAPI (/docs)

1. Start the app: `docker compose up --build`, then open http://localhost:8000/docs
2. **POST /users/register** → Try it out → body `{"username": "alice", "email": "alice@example.com", "password": "SecurePass123"}` → Execute → **201**
3. **POST /users/login** → body `{"username": "alice", "password": "SecurePass123"}` → **200**. Copy the `access_token` value.
4. Click the green **Authorize** button (top right), paste the token, click **Authorize**, then **Close**.
5. **POST /calculations** → `{"a": 10, "b": 4, "type": "Sub"}` → **201**, with result `6`.
6. **GET /calculations** → lists it. **GET /calculations/{id}** → returns it.
7. **PUT /calculations/{id}** → `{"a": 3, "b": 5, "type": "Multiply"}` → result `15`.
8. **DELETE /calculations/{id}** → **204**. A GET on the same id now returns **404**.
9. Error checks: a wrong password at login → **401**; `{"a": 1, "b": 0, "type": "Divide"}` → **422**; any calculation route without Authorize → **401**.

## Running from Docker Hub
~~~bash
docker pull desaiveds/module12_is601:latest
docker run -p 8000:8000 desaiveds/module12_is601:latest
~~~
(The user and calculation routes need a PostgreSQL database; use `docker compose up` for the full stack.)

## CI/CD Pipeline

`.github/workflows/ci-cd.yml` runs on every push and pull request to `main`:
1. **test:** starts a PostgreSQL 16 service container and runs the unit and integration tests. It fails if coverage drops below 90%.
2. **security:** builds the image and scans it with Trivy.
3. **deploy:** on pushes to `main`, pushes `desaiveds/module12_is601:latest` and `:<commit-sha>` to Docker Hub, using the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.

## Previous Modules
- **Module 11:** Calculation model, Pydantic validation, Factory pattern
- **Module 10:** User model with bcrypt password hashing
