"""Shared near-miss and hazard report helpers."""

from datetime import date
from decimal import Decimal

from .common import Connection, Row
from .drills_csv import csv_cell as _csv_cell

__all__ = [
    "IMPORT_COLUMNS",
    "KINDS",
    "_csv_cell",
    "_status",
    "median_open_age",
    "median_open_age_days",
    "median_open_age_text",
]

KINDS = {"near_miss": "Near miss", "hazard": "Hazard"}
IMPORT_COLUMNS = [
    "report_id",
    "kind",
    "site",
    "reported_date",
    "reporter",
    "location",
    "description",
    "immediate_action",
]


def _status(row: Row) -> str:
    if row["withdrawn"]:
        return "withdrawn"
    if row["action_id"]:
        return "converted"
    return "open"


def median_open_age_days(ages: list[int]) -> Decimal | None:
    """Median age in days of the live open reports.

    The middle age, or the mean of the two middle ages for an
    even count (NIST/SEMATECH e-Handbook of Statistical Methods,
    section 1.3.5.1,
    https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
    Each live open report counts once at today minus the reported
    date entered for it; no typical age or closing deadline is
    set against the median. No live open report is undefined,
    never zero.
    """
    if not ages:
        return None
    ordered = sorted(ages)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Decimal(ordered[middle])
    return (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2


def median_open_age_text(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.normalize(), "f")


def median_open_age(conn: Connection, today: date) -> tuple[Decimal | None, int]:
    """Median age and count over every live open report.

    Withdrawn and converted reports are outside it: a withdrawn
    report is not waiting, and a converted report's work is
    counted once on its corrective action, not here.
    """
    ages = [
        (today - date.fromisoformat(row[0])).days
        for row in conn.execute(
            "SELECT reported_date FROM hazard_reports "
            "WHERE withdrawn=0 AND action_id IS NULL"
        )
    ]
    return median_open_age_days(ages), len(ages)
