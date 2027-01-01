"""Equipment/ladder inspection pieces both pages share.

Ladders are equipment items, so the correction values, the
correction write and the history block are one implementation;
the two pages differ only in route prefix and in whether the
void line comes before the correction form.
"""

from datetime import date

from .. import store
from .common import Connection, Fields, Row, esc
from .equipment_common import (
    corrected_inspection_date,
    corrected_inspection_result_notes,
    duplicate_inspection_error,
)


def corrected_inspection_values(
    f: Fields,
    row: Row | None,
    today: date,
    fail_notes_error: str,
) -> tuple[date | None, str, str, list[str]]:
    """Void refusal plus corrected date/result/notes and errors."""
    errors: list[str] = []
    if row is not None and row["void_reason"]:
        errors.append(
            "That inspection is void; restore it before correcting "
            "the inspector, nothing changed."
        )
    when, date_errors = corrected_inspection_date(
        f,
        str(row["inspection_date"]) if row is not None else "",
        today,
    )
    errors += date_errors
    result, notes, result_errors = corrected_inspection_result_notes(
        f,
        str(row["result"]) if row is not None else "",
        str(row["notes"] or "") if row is not None else "",
        fail_notes_error=fail_notes_error,
    )
    errors += result_errors
    return when, result, notes, errors


def apply_inspection_correction(
    conn: Connection,
    row: Row,
    inspector: str,
    when: date,
    result: str,
    notes: str,
    reason: str,
    same: tuple[bool, bool, bool, bool],
    today: date | None,
) -> None:
    """Write the corrected inspection and its audit line."""
    same_inspector, same_date, same_result, same_notes = same
    changes = []
    if not same_inspector:
        changes.append(f"inspector {row['inspector']} -> {inspector}")
    if not same_date:
        changes.append(
            f"inspection_date {row['inspection_date']} -> {when.isoformat()}"
        )
    if not same_result:
        changes.append(f"result {row['result']} -> {result}")
    if not same_notes:
        changes.append(f"notes {row['notes'] or ''} -> {notes}")
    note = "; ".join(changes) + f": {reason}"
    conn.execute(
        "UPDATE equipment_inspections SET inspector=?, inspection_date=?, "
        "result=?, notes=?, "
        "correction_note=CASE WHEN correction_note='' THEN ? "
        "ELSE correction_note || '; ' || ? END WHERE id=?",
        (inspector, when.isoformat(), result, notes, note, note, row["id"]),
    )
    store.audit(
        conn,
        "equipment",
        row["item_code"],
        "inspection inspector corrected",
        note,
        on=today,
    )


def _correct_form(prefix: str, h: Row) -> str:
    return (
        f"<form method='post' action='/{prefix}/inspection/"
        f"{h['id']}/correct-inspector'>"
        "<input name='inspector' placeholder='correct inspector name'>"
        f"<input name='inspection_date' "
        f"value='{esc(h['inspection_date'])}' "
        "placeholder='inspection YYYY-MM-DD'>"
        "<select name='result' required>"
        "<option value=''>— result —</option>"
        f"<option value='pass'"
        f"{' selected' if h['result'] == 'pass' else ''}>pass</option>"
        f"<option value='fail'"
        f"{' selected' if h['result'] == 'fail' else ''}>"
        "fail — out of service</option></select>"
        f"<input name='notes' value='{esc(h['notes'])}' "
        "placeholder='notes / defect found'>"
        "<input name='reason' placeholder='correction reason'>"
        "<button>Correct inspection</button></form>"
    )


def _void_form(prefix: str, h: Row) -> str:
    return (
        f"<form method='post' action='/{prefix}/inspection/"
        f"{h['id']}/void'><input name='reason' "
        "placeholder='void reason'><button>Void</button></form>"
    )


def _restore_form(prefix: str, h: Row) -> str:
    return (
        f" <i>void: {esc(h['void_reason'])}</i>"
        f"<form method='post' action='/{prefix}/inspection/"
        f"{h['id']}/restore'><input name='reason' "
        "placeholder='restore reason'>"
        "<button>Restore inspection</button></form>"
    )


def inspection_history_html(
    conn: Connection, item: Row, prefix: str, *, void_first: bool
) -> str:
    """Inspection history rows with correct/void/restore forms."""
    history = conn.execute(
        "SELECT * FROM equipment_inspections WHERE item_id=? "
        "ORDER BY inspection_date, id",
        (item["id"],),
    ).fetchall()
    parts = []
    for h in history:
        if void_first:
            actions = (
                _restore_form(prefix, h)
                if h["void_reason"]
                else _correct_form(prefix, h) + _void_form(prefix, h)
            )
        else:
            actions = ("" if h["void_reason"] else _correct_form(prefix, h)) + (
                _restore_form(prefix, h) if h["void_reason"] else _void_form(prefix, h)
            )
        parts.append(
            f"<div>{esc(h['inspection_date'])} {esc(h['result'])} by "
            f"{esc(h['inspector'])}"
            + (f" — {esc(h['notes'])}" if h["notes"] else "")
            + (
                f" <i>corrected: {esc(h['correction_note'])}</i>"
                if h["correction_note"]
                else ""
            )
            + actions
            + "</div>"
        )
    return "".join(parts)


def duplicate_inspection_errors(
    conn: Connection,
    item: Row,
    when: date,
    inspector: str,
    result: str,
    notes: str,
    exclude_id: object,
) -> list[str]:
    duplicate = duplicate_inspection_error(
        conn, item, when, inspector, result, notes, exclude_id=exclude_id
    )
    return [duplicate] if duplicate else []
