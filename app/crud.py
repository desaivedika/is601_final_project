"""Database operations for users and calculations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.calculation import Calculation
from app.models.user import User
from app.schemas.calculation import CalculationCreate
from app.schemas.user import UserCreate, UserUpdate


class DuplicateUserError(Exception):
    """Raised when the username or email is already registered."""


class IncorrectPasswordError(Exception):
    """Raised when the current password given for a password change is wrong."""


# ---------- Users ----------

def create_user(db: Session, user_in: UserCreate) -> User:
    """Create a user, storing only a hash of the password."""
    user = User(username=user_in.username, email=user_in.email)
    user.set_password(user_in.password)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateUserError("Username or email already exists") from exc
    db.refresh(user)
    return user


def get_user(db: Session, user_id: int) -> User | None:
    """Return the user with this id, or None."""
    return db.get(User, user_id)


def get_user_by_username(db: Session, username: str) -> User | None:
    """Return the user with this username, or None."""
    return db.scalars(select(User).where(User.username == username)).first()


def authenticate_user(db: Session, username_or_email: str, password: str) -> User | None:
    """Return the user if the username/email and password match, otherwise None."""
    stmt = select(User).where(
        (User.username == username_or_email) | (User.email == username_or_email)
    )
    user = db.scalars(stmt).first()
    if user is None or not user.check_password(password):
        return None
    return user


def update_user_profile(db: Session, user: User, update: UserUpdate) -> User:
    """Change the user's username and/or email.

    Only fields that were sent are changed. The unique constraints on username
    and email are enforced by the database, so a clash becomes DuplicateUserError.
    """
    if update.username is not None:
        user.username = update.username
    if update.email is not None:
        user.email = update.email
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateUserError("Username or email already exists") from exc
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    """Replace the user's password after verifying the current one.

    The new password is hashed with bcrypt (via User.set_password); the plain
    text is never stored.
    """
    if not user.check_password(current_password):
        raise IncorrectPasswordError("Current password is incorrect")
    user.set_password(new_password)
    db.commit()


# ---------- Calculations ----------

def create_calculation(db: Session, calc_in: CalculationCreate, user_id: int) -> Calculation:
    """Compute the result with the factory and store the calculation for a user."""
    calculation = Calculation(a=calc_in.a, b=calc_in.b, type=calc_in.type.value, user_id=user_id)
    calculation.result = calculation.compute_result()
    db.add(calculation)
    db.commit()
    db.refresh(calculation)
    return calculation


def get_calculation(db: Session, calculation_id: int) -> Calculation | None:
    """Return the calculation with this id, or None."""
    return db.get(Calculation, calculation_id)


def list_calculations_for_user(db: Session, user_id: int) -> list[Calculation]:
    """Return all calculations that belong to a user, oldest first."""
    stmt = select(Calculation).where(Calculation.user_id == user_id).order_by(Calculation.id)
    return list(db.scalars(stmt))


def update_calculation(db: Session, calculation: Calculation, calc_in: CalculationCreate) -> Calculation:
    """Replace a calculation's operands and type, then recompute and save the result."""
    calculation.a = calc_in.a
    calculation.b = calc_in.b
    calculation.type = calc_in.type.value
    calculation.result = calculation.compute_result()
    db.commit()
    db.refresh(calculation)
    return calculation


def delete_calculation(db: Session, calculation: Calculation) -> None:
    """Permanently delete a calculation."""
    db.delete(calculation)
    db.commit()