"""Calculation routes (BREAD). Every route requires a logged-in user, and users
can only see and change their own calculations."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app import crud
from app.auth import get_current_user
from app.database import get_db
from app.models.calculation import Calculation
from app.models.user import User
from app.schemas.calculation import CalculationCreate, CalculationRead, CalculationStats
from app.stats import summarize_calculations

router = APIRouter(prefix="/calculations", tags=["Calculations"])


def get_owned_calculation(calc_id: int, user: User, db: Session) -> Calculation:
    """Return the calculation if it exists and belongs to user, otherwise raise 404."""
    calculation = crud.get_calculation(db, calc_id)
    if calculation is None or calculation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Calculation not found")
    return calculation


@router.get("", response_model=list[CalculationRead])
def browse_calculations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Browse: list the current user's calculations."""
    return crud.list_calculations_for_user(db, user.id)


# Declared before /{calc_id}, so "stats" is never parsed as a calculation id.
@router.get("/stats", response_model=CalculationStats)
def calculation_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Report: totals, count per type and averages for the current user's calculations."""
    return summarize_calculations(crud.list_calculations_for_user(db, user.id))


@router.get("/{calc_id}", response_model=CalculationRead)
def read_calculation(calc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Read: return one calculation by id."""
    return get_owned_calculation(calc_id, user, db)


@router.put("/{calc_id}", response_model=CalculationRead)
def edit_calculation(
    calc_id: int,
    calc_in: CalculationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Edit: replace a calculation's a, b and type; the result is recomputed."""
    calculation = get_owned_calculation(calc_id, user, db)
    return crud.update_calculation(db, calculation, calc_in)


@router.post("", response_model=CalculationRead, status_code=status.HTTP_201_CREATED)
def add_calculation(
    calc_in: CalculationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add: create a calculation for the current user."""
    return crud.create_calculation(db, calc_in, user.id)


@router.delete("/{calc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calculation(calc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete: permanently remove a calculation."""
    calculation = get_owned_calculation(calc_id, user, db)
    crud.delete_calculation(db, calculation)
    return Response(status_code=status.HTTP_204_NO_CONTENT)