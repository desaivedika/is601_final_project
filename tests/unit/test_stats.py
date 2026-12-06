"""Unit tests for the calculation statistics logic (no database)."""

from app.models.calculation import Calculation
from app.stats import summarize_calculations


def calc(a, b, calc_type, result):
    return Calculation(a=a, b=b, type=calc_type, result=result)


def test_summary_of_no_calculations():
    stats = summarize_calculations([])
    assert stats == {
        "total": 0,
        "count_by_type": {"Add": 0, "Sub": 0, "Multiply": 0, "Divide": 0},
        "average_a": None,
        "average_b": None,
        "average_result": None,
        "most_used_type": None,
    }


def test_summary_counts_and_averages():
    stats = summarize_calculations([
        calc(2, 3, "Add", 5),
        calc(10, 4, "Sub", 6),
        calc(6, 7, "Multiply", 42),
        calc(1, 1, "Add", 2),
    ])
    assert stats["total"] == 4
    assert stats["count_by_type"] == {"Add": 2, "Sub": 1, "Multiply": 1, "Divide": 0}
    assert stats["most_used_type"] == "Add"
    assert stats["average_a"] == 4.75       # (2 + 10 + 6 + 1) / 4
    assert stats["average_b"] == 3.75       # (3 + 4 + 7 + 1) / 4
    assert stats["average_result"] == 13.75  # (5 + 6 + 42 + 2) / 4


def test_averages_are_rounded():
    stats = summarize_calculations([calc(1, 3, "Divide", 1 / 3)])
    assert stats["average_result"] == 0.3333


def test_most_used_tie_goes_to_first_listed_type():
    stats = summarize_calculations([calc(9, 3, "Divide", 3), calc(1, 2, "Sub", -1)])
    assert stats["most_used_type"] == "Sub"


def test_missing_results_are_ignored_in_average():
    stats = summarize_calculations([calc(1, 1, "Add", 2), calc(1, 1, "Add", None)])
    assert stats["total"] == 2
    assert stats["average_result"] == 2