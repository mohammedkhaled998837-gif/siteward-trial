"""Shared incident follow-up label and median completion days.

Privacy cases are never named. The median completion is the
middle number of days from the incident date to the done date
of the live done follow-up items, or the mean of the two middle
numbers for an even count (NIST/SEMATECH e-Handbook of
Statistical Methods, section 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
OSHA incident-investigation guidance sets no follow-up deadline
or typical completion time, so none is set against the median;
open and withdrawn items are outside it, and no live done item
is undefined, never zero.
"""

from datetime import date
from decimal import Decimal

from ..importing_common import identity_key
from .common import Connection, Row, median_value


def live_followup_item_id(
    conn: Connection, incident_id: int, item: str, exclude_id: int = 0
) -> str | None:
    """Follow-up ID of the live item with this identity, if any.

    Case, spacing and invisible-format variants of the item text
    are the same item, never a second live follow-up splitting
    the count; a withdrawn item does not block.
    """
    wanted = identity_key(item)
    rows = conn.execute(
        "SELECT id, followup_id, item FROM incident_followups "
        "WHERE incident_id=? AND withdrawn=0 AND id<>?",
        (incident_id, exclude_id),
    ).fetchall()
    for row in rows:
        if identity_key(row["item"]) == wanted:
            return str(row["followup_id"])
    return None


def incident_label(r: Row) -> str:
    if r["privacy_case"]:
        who = "Privacy Case"
    else:
        who = r["case_number"] or f"incident {r['incident_id']}"
    return f"{who} · {r['incident_date']} · {r['site_name']}"


def completion_days(rows: list[Row]) -> list[int]:
    """Days from incident to done for every live done item."""
    return [
        (
            date.fromisoformat(r["done_date"]) - date.fromisoformat(r["incident_date"])
        ).days
        for r in rows
        if not r["withdrawn"] and r["status"] == "done" and r["done_date"]
    ]


def median_completion_days(days: list[int]) -> Decimal | None:
    return median_value(days)


def median_completion_text(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.normalize(), "f")


def done_date_error(done_date: str, incident_date: str, today: date) -> str | None:
    """Refusal for a done date that has not happened, or None.

    A follow-up is done on a day that happened: after today it
    has not happened yet, and before its incident there was
    nothing to follow up. Either would falsify the done count
    and the median completion days.
    """
    if done_date > today.isoformat():
        return (
            f"done_date {done_date} is after today "
            f"{today.isoformat()}; a done item is done on a day "
            "that happened. Nothing was saved."
        )
    if done_date < incident_date:
        return (
            f"done_date {done_date} is before the incident "
            f"{incident_date}; there was nothing to follow up yet. "
            "Nothing was saved."
        )
    return None


def due_date_error(due_date: str, incident_date: str) -> str | None:
    """Refusal for a due date before its incident, or None.

    The follow-up exists because of the incident, so it cannot
    fall due before the incident happened; that would make the
    item overdue for work that did not exist yet. A due date in
    the past but after the incident stands as entered.
    """
    if due_date < incident_date:
        return (
            f"due_date {due_date} is before the incident "
            f"{incident_date}; there was nothing to follow up yet. "
            "Nothing was saved."
        )
    return None
