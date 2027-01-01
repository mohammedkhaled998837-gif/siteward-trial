"""Confined-space entry conflict helpers, split from
confined_actions.py by job; confined_actions re-exports
these names unchanged.
"""

from datetime import datetime

from ..importing_common import identity_key
from .common import Connection, Row, moment

_moment = moment


def _entry_overlaps(row: Row, start: datetime | None, end: datetime | None) -> bool:
    """Whether a standing entry overlaps [start, end).

    An entry is the interval [entered_at, exited_at), open-ended
    while no exit is recorded. With no start given (an attendant
    change on an open entry, which names who is outside now) only
    entries still open count, as before. Touching endpoints do
    not overlap: an exit at 12:00 and an entry at 12:00 stand.
    """
    if start is None:
        return not row["exited_at"]
    other_start = _moment(str(row["entered_at"]))
    if other_start is None:
        return not row["exited_at"]
    other_end = _moment(str(row["exited_at"])) if row["exited_at"] else None
    if row["exited_at"] and other_end is None:
        return False
    return (end is None or other_start < end) and (
        other_end is None or other_end > start
    )


def _entry_interval(row: Row) -> str:
    return f"{row['entered_at']} to {row['exited_at'] or 'still inside'}"


def _inside_conflicts(
    conn: Connection,
    entrants: list[str],
    exclude_pk: object = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[tuple[str, str, str]]:
    """Entrants inside another standing entry over [start, end).

    Returns (recorded name, entry ID, interval) per conflict, so a
    backdated entry typed in after the standing entry's exit was
    recorded is refused naming that entry, not accepted because
    nobody is inside it any more.
    """
    wanted = {identity_key(name) for name in entrants}
    conflicts: list[tuple[str, str, str]] = []
    rows = conn.execute(
        "SELECT id, entry_id, entrants, entered_at, exited_at "
        "FROM confined_entries WHERE withdrawn=0 ORDER BY id"
    ).fetchall()
    for row in rows:
        if exclude_pk is not None and row["id"] == exclude_pk:
            continue
        if not _entry_overlaps(row, start, end):
            continue
        for name in row["entrants"].split(";"):
            name = name.strip()
            conflict = (name, str(row["entry_id"]), _entry_interval(row))
            if identity_key(name) in wanted and conflict not in conflicts:
                conflicts.append(conflict)
    return conflicts


def _attendant_conflicts(
    conn: Connection,
    entrants: list[str],
    attendant: str,
    exclude_pk: object = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[str]:
    """Cross-role conflicts with other standing entries.

    The attendant stays outside for the duration (1926.1204(f)):
    a person recorded inside another entry over the same minutes
    cannot attend this one, and this entry's entrants cannot
    include the attendant on another entry over the same minutes,
    who would leave that space with nobody outside. Attending
    more than one entry is not refused here; only
    inside-versus-attendant conflicts are.
    """
    errors: list[str] = []
    entrant_keys = {identity_key(name) for name in entrants}
    attendant_key = identity_key(attendant) if attendant else ""
    rows = conn.execute(
        "SELECT id, entry_id, entrants, attendant, entered_at, exited_at "
        "FROM confined_entries WHERE withdrawn=0 ORDER BY id"
    ).fetchall()
    for row in rows:
        if exclude_pk is not None and row["id"] == exclude_pk:
            continue
        if not _entry_overlaps(row, start, end):
            continue
        for name in row["entrants"].split(";"):
            name = name.strip()
            if name and attendant_key and identity_key(name) == attendant_key:
                errors.append(
                    f"attendant '{name}' is already inside on entry "
                    f"{row['entry_id']} ({_entry_interval(row)}); the "
                    "attendant stays outside (1926.1204(f)), so nobody "
                    "is recorded in two places at once and nothing "
                    "was saved."
                )
        other_attendant = str(row["attendant"] or "").strip()
        if other_attendant and identity_key(other_attendant) in entrant_keys:
            errors.append(
                f"entrant '{other_attendant}' is the attendant on entry "
                f"{row['entry_id']} ({_entry_interval(row)}); the "
                "attendant stays outside (1926.1204(f)), so that entry "
                "is not left with nobody outside and nothing was saved."
            )
    return errors


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "closed" if entry["exited_at"] else "open"


def correction_history(conn: Connection, entry: Row) -> str:
    """Every recorded correction, old -> new with its reason.

    Attendant and entry supervisor corrections live in the audit
    log and show on the entry page; the CSV exports name the same
    history so a corrected name never reads as first recorded.
    """
    parts = [
        ("attendant" if a["event"] == "attendant_changed" else "entry supervisor")
        + f" changed {a['event_date']}: {a['detail']}"
        for a in conn.execute(
            "SELECT event, event_date, detail FROM audit_log "
            "WHERE entity='confined_entry' AND entity_id=? "
            "AND event IN ('attendant_changed', 'supervisor_changed') "
            "ORDER BY id",
            (entry["entry_id"],),
        ).fetchall()
    ]
    if entry["correction_note"]:
        parts.append(str(entry["correction_note"]))
    return "; ".join(parts)
