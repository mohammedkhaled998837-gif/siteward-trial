"""SQLite storage. One database file; photos/documents kept as blobs."""

import sqlite3
from datetime import date
from typing import cast

from . import clock


def latest_issued_any(
    conn: sqlite3.Connection,
    kind: str,
    period_start: str,
    period_end: str,
) -> sqlite3.Row | None:
    """Latest version including withdrawn: version identity never reuses."""
    return cast(
        sqlite3.Row | None,
        conn.execute(
            "SELECT * FROM issued_reports WHERE kind=? AND period_start=? "
            "AND period_end=? ORDER BY version DESC, id DESC "
            "LIMIT 1",
            (kind, period_start, period_end),
        ).fetchone(),
    )


def audit(
    conn: sqlite3.Connection,
    entity: str,
    entity_id: object,
    event: str,
    detail: str = "",
    *,
    on: date | None = None,
) -> None:
    conn.execute(
        "INSERT INTO audit_log(entity,entity_id,event,detail,event_date) "
        "VALUES(?,?,?,?,?)",
        (entity, str(entity_id), event, detail, (on or clock.today()).isoformat()),
    )


__all__ = ["audit", "latest_issued_any"]
