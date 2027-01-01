"""SQLite storage. One database file; photos/documents kept as blobs."""

import sqlite3
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any, TypedDict

from .importing import ImportRow, canonical_id, identity_key, text_field
from .store_settings import WORKER_FIELDS, company_by_name, get_setting, site_by_name


class RosterImportChanges(TypedDict):
    added_workers: list[str]
    updated_workers: dict[str, dict[str, Any]]
    # The values this batch applied, per worker it added or updated,
    # so a later reversal can tell a record corrected since the
    # import from the record the batch left behind and refuse by
    # name instead of discarding that correction in silence.
    applied_workers: dict[str, dict[str, Any]]


def _sites_for_rows(
    conn: sqlite3.Connection, rows: list[ImportRow]
) -> list[sqlite3.Row]:
    """Every row's site, checked before anything is written.

    An unknown site refuses the whole batch by name; checking first
    keeps "nothing was imported" true even when the bad row follows
    valid ones.
    """
    sites: list[sqlite3.Row] = []
    for r in rows:
        site = site_by_name(conn, text_field(r, "site"))
        if site is None:
            raise ValueError(
                f"site {r['site']!r} is not recorded; nothing was imported"
            )
        sites.append(site)
    return sites


def import_roster_rows(
    conn: sqlite3.Connection, rows: Iterable[ImportRow]
) -> tuple[int, int, int, RosterImportChanges]:
    """Insert/update by employee_id.

    Returns (added, updated, unchanged, changes) where changes records
    exactly what a batch reversal must undo.
    """
    added = updated = unchanged = 0
    changes: RosterImportChanges = {
        "added_workers": [],
        "updated_workers": {},
        "applied_workers": {},
    }
    row_list = list(rows)
    for r, site in zip(row_list, _sites_for_rows(conn, row_list), strict=True):
        company = (
            company_by_name(conn, text_field(r, "company"))
            if r.get("company")
            else None
        )
        values = (
            text_field(r, "full_name"),
            text_field(r, "job_title"),
            site["id"],
            text_field(r, "hire_date"),
            text_field(r, "employment_type"),
            text_field(r, "date_of_birth"),
            text_field(r, "sex"),
            text_field(r, "address"),
            text_field(r, "day_to_day_supervised"),
            company["id"] if company else None,
        )
        emp = canonical_id(text_field(r, "employee_id"))
        existing = conn.execute(
            "SELECT * FROM workers WHERE employee_id=?", (emp,)
        ).fetchone()
        if existing is None:
            # A variant spelling (NFD/lowercase/zero-width) of a
            # recorded ID updates that worker; it never adds a
            # second row for the same person. Split
            # duplicates already in the data are refused earlier,
            # at parse time, by name.
            for cand in conn.execute("SELECT * FROM workers"):
                if identity_key(cand["employee_id"]) == identity_key(emp):
                    existing = cand
                    break
        if existing is None:
            conn.execute(
                "INSERT INTO workers(employee_id,full_name,job_title,site_id,"
                "hire_date,employment_type,date_of_birth,sex,address,"
                "day_to_day_supervised,company_id) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (emp, *values),
            )
            added += 1
            changes["added_workers"].append(emp)
            changes["applied_workers"][emp] = dict(
                zip(WORKER_FIELDS, values, strict=True)
            )
        else:
            old = (
                existing["full_name"],
                existing["job_title"],
                existing["site_id"],
                existing["hire_date"],
                existing["employment_type"],
                existing["date_of_birth"],
                existing["sex"],
                existing["address"],
                existing["day_to_day_supervised"],
                existing["company_id"],
            )
            # Blank optional fields in the file do not erase known data.
            merged = tuple(
                new if new not in ("", None) else old_v
                for new, old_v in zip(values, old, strict=True)
            )
            if merged == old:
                unchanged += 1
            else:
                conn.execute(
                    "UPDATE workers SET full_name=?,job_title=?,site_id=?,"
                    "hire_date=?,employment_type=?,date_of_birth=?,sex=?,"
                    "address=?,day_to_day_supervised=?,company_id=? "
                    "WHERE employee_id=?",
                    (*merged, existing["employee_id"]),
                )
                updated += 1
                changes["updated_workers"][existing["employee_id"]] = dict(
                    zip(WORKER_FIELDS, old, strict=True)
                )
                changes["applied_workers"][existing["employee_id"]] = dict(
                    zip(WORKER_FIELDS, merged, strict=True)
                )
    return added, updated, unchanged, changes


def existing_hours_keys(
    conn: sqlite3.Connection,
) -> set[tuple[str, str, str, str]]:
    keys: set[tuple[str, str, str, str]] = set()
    for r in conn.execute(
        "SELECT h.employee_id, s.name, h.period_start, h.period_end "
        "FROM hours_entries h JOIN sites s ON s.id=h.site_id"
    ):
        keys.add((r[0], r[1], r[2], r[3]))
    return keys


def import_hours_rows(
    conn: sqlite3.Connection, rows: list[ImportRow]
) -> tuple[int, dict[str, Any]]:
    """Returns (count, changes) for batch reversal.

    The applied entry values are recorded beside the ids so a later
    reversal can refuse by name when an entry was corrected since
    the import instead of deleting the corrected entry in silence.
    """
    ids: list[int | None] = []
    entries: list[dict[str, Any]] = []
    for r, site in zip(rows, _sites_for_rows(conn, rows), strict=True):
        cur = conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES(?,?,?,?,?)",
            (
                text_field(r, "employee_id"),
                site["id"],
                text_field(r, "period_start"),
                text_field(r, "period_end"),
                text_field(r, "hours"),
            ),
        )
        ids.append(cur.lastrowid)
        entries.append(
            {
                "id": cur.lastrowid,
                "employee_id": text_field(r, "employee_id"),
                "site_id": site["id"],
                "period_start": text_field(r, "period_start"),
                "period_end": text_field(r, "period_end"),
                "hours": text_field(r, "hours"),
            }
        )
    return len(rows), {"hours_entry_ids": ids, "hours_entries": entries}


HOURS_ALLOCATION_LABELS = {
    "by_day": "split by calendar days in each month",
    "period_start": "whole period counted in its start month",
    "month_end": "hours supplied ending at month end; a period "
    "crossing a month boundary is not allocated",
    "": "not chosen",
}


def _crosses_month(start: date, end: date) -> bool:
    return (start.year, start.month) != (end.year, end.month)


def allocated_hours(
    period_start: date,
    period_end: date,
    hours: Decimal | str,
    start: date,
    end: date,
    allocation: str,
) -> tuple[Decimal, Decimal, bool]:
    """The one hours-allocation calculation every report shares.

    Returns (allocated, unallocated, crosses_month) as Decimals.
    A period fully inside [start, end] counts whole under every
    choice. A period that only partly overlaps is never guessed:
    "by_day" (the user's chosen method) splits it by calendar
    days, "period_start" counts it whole in the report period
    containing its start, and "month_end" / no choice leave the
    overlapping share unallocated for the report to flag.
    """
    amount = Decimal(str(hours))
    crosses = _crosses_month(period_start, period_end)
    overlap_start = max(period_start, start)
    overlap_end = min(period_end, end)
    if overlap_end < overlap_start:
        if allocation == "period_start" and start <= period_start <= end:
            return amount, Decimal(0), crosses
        return Decimal(0), Decimal(0), crosses
    if period_start >= start and period_end <= end:
        return amount, Decimal(0), crosses
    if allocation == "by_day":
        period_days = (period_end - period_start).days + 1
        overlap_days = (overlap_end - overlap_start).days + 1
        allocated = amount * overlap_days / period_days
        return allocated, Decimal(0), crosses
    if allocation == "period_start":
        if start <= period_start <= end:
            return amount, Decimal(0), crosses
        return Decimal(0), Decimal(0), crosses
    # month_end / not chosen: the share inside this report period
    # cannot be known without inventing a split, so it stays
    # unallocated and the report names the period.
    period_days = (period_end - period_start).days + 1
    overlap_days = (overlap_end - overlap_start).days + 1
    return Decimal(0), amount * overlap_days / period_days, crosses


class CrossMonthEntry(TypedDict):
    id: int
    employee_id: str
    site_id: int
    period_start: str
    period_end: str
    hours: str
    allocated: str
    unallocated: str
    outside: str


class HoursBreakdown(TypedDict):
    total: Decimal
    unallocated: Decimal
    outside: Decimal
    entry_hours: Decimal
    cross_month: list[CrossMonthEntry]
    partial: list[CrossMonthEntry]
    entries: dict[str, str]
    entry_details: dict[str, CrossMonthEntry]
    allocation: str
    allocation_label: str


def hours_breakdown(
    conn: sqlite3.Connection,
    start: str,
    end: str,
    site_id: int | None = None,
) -> HoursBreakdown:
    """Allocated hours for [start, end] plus what could not be
    allocated, under the user's chosen allocation method."""
    allocation = get_setting(conn, "hours_allocation")
    if allocation not in HOURS_ALLOCATION_LABELS:
        allocation = ""
    sql = (
        "SELECT id, employee_id, site_id, period_start, "
        "period_end, hours FROM hours_entries "
        "WHERE period_end>=? AND period_start<=?"
    )
    params: list[str | int] = [start, end]
    if site_id:
        sql += " AND site_id=?"
        params.append(site_id)
    total = Decimal(0)
    unallocated = Decimal(0)
    outside = Decimal(0)
    entry_hours = Decimal(0)
    cross_month: list[CrossMonthEntry] = []
    partial: list[CrossMonthEntry] = []
    entries: dict[str, str] = {}
    details: dict[str, CrossMonthEntry] = {}
    start_d, end_d = date.fromisoformat(start), date.fromisoformat(end)
    for r in conn.execute(sql + " ORDER BY period_start, id", params):
        p_start = date.fromisoformat(r["period_start"])
        p_end = date.fromisoformat(r["period_end"])
        allocated, unalloc, crosses = allocated_hours(
            p_start, p_end, r["hours"], start_d, end_d, allocation
        )
        amount = Decimal(str(r["hours"]))
        # The three printed components of every entry overlapping
        # the period sum to the entry: allocated here + unallocated inside
        # this period + outside this period = entry hours. The
        # outside share is named, never silently dropped.
        entry_outside = amount - allocated - unalloc
        total += allocated
        unallocated += unalloc
        outside += entry_outside
        entry_hours += amount
        entries[str(r["id"])] = str(allocated)
        entry: CrossMonthEntry = {
            "id": r["id"],
            "employee_id": r["employee_id"],
            "site_id": r["site_id"],
            "period_start": r["period_start"],
            "period_end": r["period_end"],
            "hours": str(amount),
            "allocated": str(allocated),
            "unallocated": str(unalloc),
            "outside": str(entry_outside),
        }
        details[str(r["id"])] = entry
        if crosses:
            cross_month.append(entry)
        if p_start < start_d or p_end > end_d:
            partial.append(entry)
    return {
        "total": total,
        "unallocated": unallocated,
        "outside": outside,
        "entry_hours": entry_hours,
        "cross_month": cross_month,
        "partial": partial,
        "entries": entries,
        "entry_details": details,
        "allocation": allocation,
        "allocation_label": HOURS_ALLOCATION_LABELS[allocation],
    }


def hours_total(
    conn: sqlite3.Connection,
    start: str,
    end: str,
    site_id: int | None = None,
) -> Decimal:
    """Allocated hours in [start, end]; see hours_breakdown."""
    return hours_breakdown(conn, start, end, site_id)["total"]


def recordable_cases(
    conn: sqlite3.Connection,
    start: str,
    end: str,
    site_id: int | None = None,
) -> list[sqlite3.Row]:
    sql = (
        "SELECT * FROM incidents WHERE recordable=1 AND withdrawn=0 "
        "AND incident_date>=? AND incident_date<=?"
    )
    params: list[str | int] = [start, end]
    if site_id:
        sql += " AND site_id=?"
        params.append(site_id)
    return conn.execute(sql + " ORDER BY incident_date, id", params).fetchall()


__all__ = [
    "HOURS_ALLOCATION_LABELS",
    "allocated_hours",
    "existing_hours_keys",
    "hours_breakdown",
    "hours_total",
    "import_hours_rows",
    "import_roster_rows",
    "recordable_cases",
]
