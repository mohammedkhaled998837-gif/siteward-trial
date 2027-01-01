"""Scaffold due-date and status helpers, split from
scaffolds_actions.py by job; re-exported there."""

from datetime import date, timedelta

from .common import Row


def next_due(scaffold: Row, latest: Row | None) -> str:
    start = date.fromisoformat(
        latest["inspected_date"] if latest else scaffold["erected_date"]
    )
    try:
        return (
            start + timedelta(days=int(scaffold["inspection_interval_days"]))
        ).isoformat()
    except OverflowError:
        return "after 9999-12-31"


def scaffold_future_error(field: str, value: str, today: str) -> str | None:
    """Erecting and inspecting already happened; tomorrow is a typo."""
    if value > today:
        return (
            f"{field} {value} is after today {today}; it records "
            "something that already happened, so it cannot be dated "
            "tomorrow."
        )
    return None


def scaffold_status(scaffold: Row, latest: Row | None, today: str) -> str:
    if scaffold["withdrawn"]:
        return "withdrawn"
    if latest is not None and latest["result"] == "fail":
        return "do not use"
    due = next_due(scaffold, latest)
    if due < today:
        return "overdue"
    if due == today:
        return "due today"
    if latest is None:
        return "never inspected"
    return "in service"
