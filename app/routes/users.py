"""User routes: register, login, the current user's profile, password change, and read a user."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud
from app.auth import create_access_token, get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.user import MessageResponse, PasswordChange, Token, UserCreate, UserLogin, UserRead, UserUpdate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(user_in: UserCreate, db: Session = Depends(get_db)):
    """Register a new user. The password is hashed before it is stored."""
    try:
        user = crud.create_user(db, user_in)
    except crud.DuplicateUserError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info("Registered user %s", user.username)
    return user


@router.post("/login", response_model=Token)
def login_user(credentials: UserLogin, db: Session = Depends(get_db)):
    """Check the password against the stored hash and return a JWT access token."""
    user = crud.authenticate_user(db, credentials.username, credentials.password)
    if user is None:
        logger.warning("Failed login for %s", credentials.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    logger.info("User %s logged in", user.username)
    return Token(access_token=create_access_token(user.id), user=user)


# The /me routes are declared before /{user_id}, so "me" is never parsed as an id.

@router.get("/me", response_model=UserRead)
def read_current_user(user: User = Depends(get_current_user)):
    """Return the logged-in user. Requires a valid Bearer token."""
    return user


@router.patch("/me", response_model=UserRead)
def update_current_user(
    update: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the logged-in user's username and/or email (partial update)."""
    try:
        updated = crud.update_user_profile(db, user, update)
    except crud.DuplicateUserError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info("User %s updated their profile", updated.id)
    return updated


@router.post("/me/password", response_model=MessageResponse)
def change_current_user_password(
    passwords: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the logged-in user's password.

    The current password must be correct; the new one is validated by
    PasswordChange and stored only as a bcrypt hash.
    """
    try:
        crud.change_password(db, user, passwords.current_password, passwords.new_password)
    except crud.IncorrectPasswordError as exc:
        # 400, not 401: the token is valid, only the re-entered password is wrong.
        logger.warning("Wrong current password for user %s", user.id)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    logger.info("User %s changed their password", user.id)
    return MessageResponse(message="Password updated successfully")


@router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: int, db: Session = Depends(get_db)):
    """Return a user's public details (never the password hash)."""
    user = crud.get_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user