"""SQLite storage. One database file; photos/documents kept as blobs."""

import sqlite3
from typing import cast

from . import clock
from .importing import identity_key
from .store_settings import get_setting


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
) -> None:
    conn.execute(
        "INSERT INTO action_history(action_id,event_date,event,detail) VALUES(?,?,?,?)",
        (action_id, clock.today().isoformat(), event, detail),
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
) -> int | None:
    cur = conn.execute(
        "INSERT INTO applied_files(kind,filename,content_hash,applied_date,"
        "rows_imported,reversal) VALUES(?,?,?,?,?,?)",
        (
            kind,
            filename,
            content_hash,
            clock.today().isoformat(),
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
    hours periods starting earlier, and live cases (linked by ID or
    recorded under the name only) incident earlier. A hire date moved
    after them would make the worker hired after their own case."""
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
    return sorted(found, key=lambda item: item[1])


def site_records_outside(
    conn: sqlite3.Connection,
    site_id: int | str,
    opened: str = "",
    closed: str = "",
) -> list[tuple[str, str]]:
    """(kind, date) live records at a site dated before an opening
    date or after a closure date. No happened record (hours,
    inspection, observation, case, toolbox talk, meeting, drill,
    and the rest below) can be dated outside the site's life, so
    moving the opening later or closing earlier must not strand the
    records already there."""
    found = []

    def outside(day: str) -> bool:
        return bool((opened and day < opened) or (closed and day > closed))

    # Hours count in the month their period starts, so a period
    # starting inside the site's life is not stranded by a closure
    # falling inside that period; a period starting outside is.
    for r in conn.execute(
        "SELECT period_start FROM hours_entries WHERE site_id=?", (site_id,)
    ):
        if outside(r["period_start"]):
            found.append(("hours period", r["period_start"]))
    for table, column, kind, live in (
        ("incidents", "incident_date", "injury case", "withdrawn=0"),
        ("inspections", "inspection_date", "inspection", "withdrawn=0"),
        ("observations", "observed_date", "observation", "withdrawn=0"),
        ("hazard_reports", "reported_date", "hazard report", "withdrawn=0"),
        ("toolbox_talks", "talk_date", "toolbox talk", "withdrawn=0"),
        ("committee_meetings", "meeting_date", "meeting", "withdrawn=0"),
        ("emergency_drills", "drill_date", "drill", "withdrawn=0"),
        ("exposure_samples", "sampled_date", "exposure sample", "withdrawn=0"),
        ("job_hazard_analyses", "prepared_date", "JHA", "1=1"),
        ("lone_worker_shifts", "work_date", "lone shift", "withdrawn=0"),
        ("safety_walks", "walk_date", "safety walk", "withdrawn=0"),
        (
            "sub_orientation_sessions",
            "session_date",
            "orientation session",
            "withdrawn=0",
        ),
        ("visitor_entries", "substr(entry_at,1,10)", "visitor entry", "withdrawn=0"),
        ("weather_stops", "substr(stopped_at,1,10)", "weather stop", "withdrawn=0"),
        ("loto_entries", "substr(applied_at,1,10)", "lockout", "withdrawn=0"),
        ("emergency_cards", "verified_date", "emergency card", "withdrawn=0"),
        ("visitor_inductions", "induction_date", "visitor induction", "withdrawn=0"),
        ("scaffolds", "erected_date", "scaffold", "withdrawn=0"),
        ("excavations", "opened_date", "excavation", "withdrawn=0"),
        ("fall_areas", "opened_date", "fall area", "withdrawn=0"),
        ("first_aid_kits", "placed_date", "first-aid kit", "withdrawn=0"),
        ("gfci_items", "in_service_date", "GFCI item", "withdrawn=0"),
        (
            "electrical_installations",
            "in_service_date",
            "electrical installation",
            "withdrawn=0",
        ),
        ("tools", "in_service_date", "tool", "withdrawn=0"),
        ("heat_plan_checks", "check_date", "heat plan check", "withdrawn=0"),
        ("heat_readings", "substr(measured_at,1,10)", "heat reading", "withdrawn=0"),
    ):
        for r in conn.execute(
            f"SELECT {column} AS day FROM {table} WHERE site_id=? AND {live}",
            (site_id,),
        ):
            if r["day"] and outside(r["day"]):
                found.append((kind, r["day"]))
    if opened:
        # An action's lifecycle date is its due date; open actions
        # due after a closure are faced on the closure form itself
        # (transferred or closed with evidence), so only an opening
        # moved after a due date strands one.
        for r in conn.execute(
            "SELECT due_date FROM actions WHERE site_id=? AND status<>'withdrawn'",
            (site_id,),
        ):
            if r["due_date"] < opened:
                found.append(("action", r["due_date"]))
    return sorted(found, key=lambda item: item[1])
