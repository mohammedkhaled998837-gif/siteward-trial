"""SQLite storage. One database file; photos/documents kept as blobs."""

import sqlite3
from datetime import date
from typing import cast

from . import clock
from .importing import identity_key
from .store_cases_outside import site_records_outside
from .store_settings import get_setting

__all__ = [
    "applied_file",
    "current_manager",
    "existing_hours_periods",
    "live_name_only_cases",
    "log_action",
    "name_key",
    "next_case_number",
    "record_applied_file",
    "site_is_closed",
    "site_records_outside",
    "worker_records_before",
]


def next_case_number(conn: sqlite3.Connection, site_id: int, year: int) -> str:
    """Case numbers run per establishment per year: 2026-01, 2026-02, ..."""
    rows = conn.execute(
        "SELECT case_number FROM incidents WHERE site_id=? AND case_number LIKE ?",
        (site_id, f"{year}-%"),
    ).fetchall()
    highest = 0
    for (number,) in rows:
        suffix = number[len(str(year)) + 1 :]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"{year}-{highest + 1:02d}"


def log_action(
    conn: sqlite3.Connection,
    action_id: int,
    event: str,
    detail: str = "",
    *,
    on: date | None = None,
) -> None:
    conn.execute(
        "INSERT INTO action_history(action_id,event_date,event,detail) VALUES(?,?,?,?)",
        (action_id, (on or clock.today()).isoformat(), event, detail),
    )


def existing_hours_periods(
    conn: sqlite3.Connection,
) -> list[tuple[str, str, str, str, str]]:
    """(employee_id, site_name, start, end, hours) for overlap and
    impossible-total checks."""
    return [
        (r[0], r[1], r[2], r[3], r[4])
        for r in conn.execute(
            "SELECT h.employee_id, s.name, h.period_start, h.period_end, "
            "h.hours FROM hours_entries h JOIN sites s ON s.id=h.site_id"
        )
    ]


def applied_file(
    conn: sqlite3.Connection, kind: str, content_hash: str
) -> sqlite3.Row | None:
    return cast(
        sqlite3.Row | None,
        conn.execute(
            "SELECT * FROM applied_files WHERE kind=? AND content_hash=? "
            "AND reversed_date=''",
            (kind, content_hash),
        ).fetchone(),
    )


def record_applied_file(
    conn: sqlite3.Connection,
    kind: str,
    filename: str,
    content_hash: str,
    rows_imported: int,
    reversal: str = "",
    *,
    on: date | None = None,
) -> int | None:
    cur = conn.execute(
        "INSERT INTO applied_files(kind,filename,content_hash,applied_date,"
        "rows_imported,reversal) VALUES(?,?,?,?,?,?)",
        (
            kind,
            filename,
            content_hash,
            (on or clock.today()).isoformat(),
            rows_imported,
            reversal,
        ),
    )
    return cur.lastrowid


def current_manager(conn: sqlite3.Connection) -> str:
    return get_setting(conn, "safety_manager_name")


def site_is_closed(site: sqlite3.Row, on_date: str = "") -> bool:
    """Closed for new entries dated after the closure date."""
    try:
        closed = site["closed_date"] or ""
    except (KeyError, IndexError, TypeError):
        return False
    if not closed:
        return False
    return not on_date or on_date > closed


def name_key(name: str | None) -> str:
    """Person-name identity: case, zero-width and extra-space
    respellings of one name are the same person."""
    return " ".join(identity_key(name or "").split())


def live_name_only_cases(
    conn: sqlite3.Connection, full_name: str | None
) -> list[sqlite3.Row]:
    """Live cases recorded under this name with no employee ID.

    Such a case counts in the injury rate and blocks deleting the
    worker; renaming the worker first must not slip that guard and
    leave the case naming nobody while the hours leave with the
    delete."""
    key = name_key(full_name)
    return [
        r
        for r in conn.execute(
            "SELECT * FROM incidents WHERE withdrawn=0 AND "
            "(worker_employee_id IS NULL OR TRIM(worker_employee_id)='')"
        )
        if name_key(r["employee_name"]) == key
    ]


def worker_records_before(
    conn: sqlite3.Connection,
    employee_id: str | None,
    full_name: str | None,
    hire_date: str,
) -> list[tuple[str, str]]:
    """(kind, date) records of this worker dated before a hire date:
    hours periods starting earlier, live cases (linked by ID or
    recorded under the name only) incident earlier, and the work
    records that only a hired worker can have — a standing PPE
    issue, an equipment assignment, a standing lone shift, a
    toolbox talk attended and a standing (not cancelled) permit
    naming the worker. A hire date moved after them would make
    the worker hired after their own case and their own work.
    Training is not counted: a certificate taken with a previous
    employer before this hire is a real record."""
    if not hire_date:
        return []
    key = identity_key(employee_id or "")
    found = []
    for r in conn.execute("SELECT employee_id, period_start FROM hours_entries"):
        if (
            identity_key(r["employee_id"] or "") == key
            and r["period_start"] < hire_date
        ):
            found.append(("hours period", r["period_start"]))
    for table, column, kind, live in (
        ("ppe_issues", "issued_date", "PPE issue", "withdrawn=0"),
        ("equipment_assignments", "assigned_date", "equipment assignment", "1=1"),
    ):
        for r in conn.execute(
            f"SELECT employee_id, {column} AS day FROM {table} WHERE {live}"
        ):
            if identity_key(r["employee_id"] or "") == key and r["day"] < hire_date:
                found.append((kind, r["day"]))
    for r in conn.execute(
        "SELECT w.employee_id, l.work_date AS day FROM lone_worker_shifts l "
        "JOIN workers w ON w.id=l.worker_id WHERE l.withdrawn=0"
    ):
        if identity_key(r["employee_id"] or "") == key and r["day"] < hire_date:
            found.append(("lone shift", r["day"]))
    for r in conn.execute(
        "SELECT a.employee_id, t.talk_date AS day FROM toolbox_attendance a "
        "JOIN toolbox_talks t ON t.id=a.talk_id "
        "WHERE a.present=1 AND t.withdrawn=0"
    ):
        if identity_key(r["employee_id"] or "") == key and r["day"] < hire_date:
            found.append(("toolbox talk attended", r["day"]))
    for r in conn.execute(
        "SELECT worker_employee_id, employee_name, incident_date "
        "FROM incidents WHERE withdrawn=0"
    ):
        linked = (r["worker_employee_id"] or "").strip()
        mine = (
            identity_key(linked) == key
            if linked
            else name_key(r["employee_name"]) == name_key(full_name)
        )
        if mine and r["incident_date"] < hire_date:
            found.append(("injury case", r["incident_date"]))
    for r in conn.execute(
        "SELECT starts_at, workers FROM permits "
        "WHERE state NOT IN ('cancelled', 'cancelled_retained')"
    ):
        day = str(r["starts_at"] or "")[:10]
        named = {
            identity_key(entry)
            for entry in str(r["workers"] or "").split(";")
            if entry.strip()
        }
        if key and key in named and day and day < hire_date:
            found.append(("permit", day))
    return sorted(found, key=lambda item: item[1])
