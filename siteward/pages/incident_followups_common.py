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

from .common import Row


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
    if not days:
        return None
    ordered = sorted(days)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Decimal(ordered[middle])
    return (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2


def median_completion_text(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.normalize(), "f")
