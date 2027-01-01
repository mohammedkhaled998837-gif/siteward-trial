"""Shared near-miss and hazard report helpers."""

from datetime import date
from decimal import Decimal

from ..importing_common import identity_key
from .common import Connection, Row, median_value
from .drills_csv import csv_cell as _csv_cell

__all__ = [
    "IMPORT_COLUMNS",
    "KINDS",
    "_csv_cell",
    "_status",
    "export_status_and_action",
    "hazard_content_key",
    "hazard_corrections",
    "identical_live_hazard",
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


def hazard_content_key(values: dict[str, str]) -> tuple[str, ...]:
    """What makes two reports the same report, apart from the id."""
    return (
        values["kind"],
        values["site_id"],
        values["reported_date"],
        identity_key(values["reporter"]),
        identity_key(values["location"]),
        identity_key(values["description"]),
        identity_key(values["immediate_action"]),
    )


def identical_live_hazard(conn: Connection, values: dict[str, str]) -> str:
    """Report id of the identical live report, or '' if none.

    The same report entered, imported, corrected into, or restored
    beside a live copy would double the live and open counts; a
    withdrawn report does not block recording it again. The report
    itself (same id) is not its own copy.
    """
    key = hazard_content_key(values)
    for row in conn.execute(
        "SELECT report_id,kind,site_id,reported_date,reporter,"
        "location,description,immediate_action "
        "FROM hazard_reports WHERE withdrawn=0"
    ):
        standing = {
            name: str(row[name])
            for name in (
                "report_id",
                "kind",
                "site_id",
                "reported_date",
                "reporter",
                "location",
                "description",
                "immediate_action",
            )
        }
        if identity_key(standing["report_id"]) == identity_key(values["report_id"]):
            continue
        if hazard_content_key(standing) == key:
            return standing["report_id"]
    return ""


def hazard_corrections(conn: Connection, report_id: int) -> list[Row]:
    """Corrections recorded for this report, oldest first.

    The reason is required at correction time and the audit detail
    names old and new values, so the report page and the CSV read
    the same history instead of the corrected words looking
    original. Withdrawals and restores ride the same history, so a
    restored report does not read as never withdrawn.
    """
    return conn.execute(
        "SELECT event, event_date, detail FROM audit_log "
        "WHERE entity='hazard_report' AND entity_id=? "
        "AND event IN ('corrected', 'withdrawn', 'restored') ORDER BY id",
        (report_id,),
    ).fetchall()


def _status(row: Row) -> str:
    """Live status of a report, reading its action where joined.

    A report whose corrective action was withdrawn is open work
    again, as Today already names it: no live action carries it.
    Callers join the action and pass its status as
    ``action_status`` (None when unconverted).
    """
    if row["withdrawn"]:
        return "withdrawn"
    if row["action_id"] and row["action_status"] != "withdrawn":
        return "converted"
    return "open"


def export_status_and_action(row: Row) -> tuple[str, object]:
    """Status and action id as the CSV export writes them.

    Only a converted report names its action: that live link is
    what the importer refuses, since the action is not in the
    file. A report open again because its action was withdrawn
    names no action, or the importer would refuse the program's
    own export and the open report could never move registers.
    """
    status = _status(row)
    return status, row["action_id"] if status == "converted" else ""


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
    return median_value(ages)


def median_open_age_text(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.normalize(), "f")


def median_open_age(conn: Connection, today: date) -> tuple[Decimal | None, int]:
    """Median age and count over every live open report.

    Withdrawn reports and reports carried by a live corrective
    action are outside it: a withdrawn report is not waiting, and
    a converted report's work is counted once on its corrective
    action, not here. A report whose action was withdrawn waits
    again, so its age counts here once more.
    """
    ages = [
        (today - date.fromisoformat(row[0])).days
        for row in conn.execute(
            "SELECT h.reported_date FROM hazard_reports h "
            "LEFT JOIN actions a ON a.id=h.action_id "
            "WHERE h.withdrawn=0 "
            "AND (h.action_id IS NULL OR a.status='withdrawn')"
        )
    ]
    return median_open_age_days(ages), len(ages)
