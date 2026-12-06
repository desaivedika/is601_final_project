"""Usage statistics for a user's calculations (extra feature).

The logic is a pure function over a list of calculations, so it can be unit
tested without a database.
"""

from collections.abc import Sequence

from app.calculation_factory import CalculationType
from app.models.calculation import Calculation


def _average(values: Sequence[float]) -> float | None:
    """Mean of the values rounded to 4 decimals, or None for an empty list."""
    return round(sum(values) / len(values), 4) if values else None


def summarize_calculations(calculations: Sequence[Calculation]) -> dict:
    """Return totals, a count per type, averages and the most used type."""
    counts = {calc_type.value: 0 for calc_type in CalculationType}
    for calc in calculations:
        counts[calc.type] += 1

    most_used = None
    if calculations:
        # Highest count wins; ties go to the type listed first (Add, Sub, Multiply, Divide).
        most_used = max(counts, key=lambda name: counts[name])

    return {
        "total": len(calculations),
        "count_by_type": counts,
        "average_a": _average([c.a for c in calculations]),
        "average_b": _average([c.b for c in calculations]),
        "average_result": _average([c.result for c in calculations if c.result is not None]),
        "most_used_type": most_used,
    }