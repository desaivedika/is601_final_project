# Final Project Reflection

## What I built
For the final project I added **user profile management and password changes** to my FastAPI calculator, plus a **usage statistics report** as an extra feature. Users can update their username or email with a partial `PATCH /users/me`, and change their password through `POST /users/me/password`. The password change requires the current password, re-hashes the new one with bcrypt, and logs the user out so they sign in again. The dashboard also gained a "Your stats" panel powered by `GET /calculations/stats`.

## Connecting it to earlier modules
The feature built directly on the semester's work:
- The bcrypt `set_password` / `check_password` methods from Module 10 handled the new password hashing, so I didn't have to write any new cryptography.
- The JWT dependency from Module 12 protected the new routes with one line each.
- The dashboard from Module 14 only needed a new panel.

I also refactored the username and password rules into shared helper functions, so registration and profile updates use exactly the same validation instead of two copies that could drift apart.

## Design decisions
- **400 instead of 401 for a wrong current password.** The user's token is still valid; only the re-typed password is wrong. Returning 401 would have made the front-end treat it as an expired session and log the user out, which would be confusing.
- **Route order matters.** `/users/me` and `/calculations/stats` must be declared before `/users/{user_id}` and `/calculations/{calc_id}`. Otherwise FastAPI tries to read "me" or "stats" as an integer id and returns 422.
- **Logic separated from routes.** The statistics are a pure function in `app/stats.py`, and the password-change logic lives in `crud.py`. That let me unit test them without a database, using a mocked session for the password change.
- **No Alembic migration.** The feature only updates existing columns, so the schema didn't change. I documented this in the README instead of adding an empty migration.

## Testing
I wrote tests at all three levels:
- **Unit tests** cover the schemas, the hashing behavior, and the statistics math.
- **Integration tests** confirm that changes are really saved in PostgreSQL, and that after a password change only the new password can log in.
- **Playwright tests** follow the exact flow from the assignment: login → profile → change password → re-login with the new password, with the old password rejected. They also cover client-side errors, server-side errors and unauthorized access.

The final suite has 212 passing tests.

## Challenges
- **The database wasn't running.** My first integration run failed with dozens of "connection timeout" errors. The cause wasn't my code: the Docker database wasn't running. Starting Docker Desktop, bringing up the `db` container and waiting for it to become healthy fixed everything. I learned to read past the long traceback to the actual error line.
- **A flaky Playwright test.** One test added several calculations in a row and sometimes failed. After each add, it waited for the "Calculation added" message, but the message from the *previous* add was still on screen. The test typed the next calculation too early, and the form then reset while it was typing. Waiting for the new table row instead of the message made it reliable. This taught me that an E2E test must wait for a state that is unique to the step it just performed.

## What I learned
This project tied together everything from the course: FastAPI routing, SQLAlchemy models, Pydantic validation, JWT authentication, bcrypt hashing, front-end JavaScript, testing at three levels, Docker, and a CI/CD pipeline that only deploys when every test passes. Seeing a single push run 212 tests, scan the image and publish it to Docker Hub showed me how professional teams ship changes with confidence.
