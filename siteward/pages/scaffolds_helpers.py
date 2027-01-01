"""Scaffold due-date and status helpers, split from
scaffolds_actions.py by job; re-exported there."""

from collections.abc import Callable
from datetime import date, timedelta

from .common import Connection, Row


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


def scaffold_site_life_errors(
    lifecycle_error: Callable[..., str | None],
    conn: Connection,
    site: Row | None,
    scaffold: Row,
) -> list[str]:
    """Erected date and standing inspections against the site's life."""
    errors: list[str] = []
    problem = lifecycle_error(site, str(scaffold["erected_date"]), "scaffold")
    if problem:
        errors.append(problem)
    for inspection in conn.execute(
        "SELECT inspected_date FROM scaffold_inspections "
        "WHERE scaffold_pk=? AND withdrawn=0 "
        "ORDER BY inspected_date",
        (scaffold["id"],),
    ):
        problem = lifecycle_error(
            site,
            str(inspection["inspected_date"]),
            "scaffold inspection",
        )
        if problem:
            errors.append(problem)
            break
    return errors
