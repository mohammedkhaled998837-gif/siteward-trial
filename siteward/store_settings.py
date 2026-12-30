"""SQLite storage. One database file; photos/documents kept as blobs."""

import sqlite3
from typing import cast

from .importing import identity_key


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def future_horizon_days(conn: sqlite3.Connection) -> int | None:
    """The user's chosen future-date horizon in days, or None.

    No source sets how far ahead a recorded or planned date may
    lie, so there is no default: until the user chooses a horizon
    in Settings, no date is refused for being too far ahead. A
    stored value that is not a whole number is not a choice and
    imposes nothing.

    A choice with thousands of digits is still the user's
    choice, so it is never refused or crashed on: no two dates
    differ by more than 3,652,058 days, so any horizon past
    that refuses nothing and reading it as 3,652,059 changes
    no refusal (the capped number can never be named in one).
    Parsing the digits directly would raise past Python's
    int-string limit and lock the choice in, because even the
    Settings save that clears it reads the horizon first.
    """
    raw = get_setting(conn, "future_date_horizon_days").strip()
    if raw.isascii() and raw.isdigit():
        digits = raw.lstrip("0") or "0"
        if len(digits) > 7:
            return 3652059
        return min(int(digits), 3652059)
    return None


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def site_by_name(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    # Identity, not spelling: case/zero-width/NFD variants are the
    # same establishment.
    key = identity_key((name or "").strip())
    for row in conn.execute("SELECT * FROM sites"):
        if identity_key(row["name"].strip()) == key:
            return cast(sqlite3.Row, row)
    return None


def company_by_name(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    # Identity, not spelling: case/zero-width/NFD variants are the
    # same company.
    key = identity_key((name or "").strip())
    for row in conn.execute("SELECT * FROM companies"):
        if identity_key(row["name"].strip()) == key:
            return cast(sqlite3.Row, row)
    return None


WORKER_FIELDS = (
    "full_name",
    "job_title",
    "site_id",
    "hire_date",
    "employment_type",
    "date_of_birth",
    "sex",
    "address",
    "day_to_day_supervised",
    "company_id",
)


__all__ = [
    "WORKER_FIELDS",
    "company_by_name",
    "future_horizon_days",
    "get_setting",
    "set_setting",
    "site_by_name",
]
