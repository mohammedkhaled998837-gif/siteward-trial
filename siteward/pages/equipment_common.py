"""Shared equipment-register helpers and base mixin."""

from collections.abc import Callable
from datetime import date, timedelta

from .. import store
from ..importing_common import canonical_id, identity_key
from .common import Connection, Fields, PageMixin, Response, Row, interval_days_value

IMPORT_COLUMNS = ["item_id", "kind", "description", "site", "basis", "interval_days"]
BASES = ("each_use", "days")

# A defective ladder is tagged "Do Not Use" and withdrawn until
# repaired (29 CFR 1926.1053(b)(16)), so a ladder fail must name the
# defect on every door the same record is reached through — the
# Ladder screen and the Equipment register alike.
LADDER_FAIL_NOTES_ERROR = (
    "A failed ladder is tagged Do Not Use, so the defect is "
    "required in notes — what is wrong with it; nothing was saved."
)


def ladder_fail_notes_error(kind: object) -> str:
    """The defect-notes refusal for a ladder, empty for other kit."""
    return LADDER_FAIL_NOTES_ERROR if str(kind).strip().lower() == "ladder" else ""


def ladder_blank_fail_error(kind: object, result: object, notes: object) -> str:
    """Refusal when a blank-notes fail would stand on a ladder.

    Recording or correcting to a fail already refuses blank notes;
    this covers the other doors the same record is reached
    through — correcting the kind to ladder over a standing
    blank-notes fail, and restoring a void one onto an item now
    kind ladder — so no do-not-use ladder stands with no defect
    named for repair however it got there.
    """
    if str(result) == "fail" and not str(notes or "").strip():
        return ladder_fail_notes_error(kind)
    return ""


def void_reveals_blank_ladder_fail_error(
    conn: Connection,
    item_pk: object,
    item_code: object,
    kind: object,
    voiding_id: object,
) -> str:
    """Refusal when voiding would strand a blank-notes ladder fail.

    A later pass can cover an earlier blank-notes fail recorded
    before the item stood as a ladder; voiding that pass would
    leave the unnamed fail standing latest, do not use with no
    defect named for repair. Name the defect on that fail first,
    as correcting the kind to ladder already requires.
    """
    revealed: Row | None = conn.execute(
        "SELECT * FROM equipment_inspections WHERE item_id=? "
        "AND void_reason='' AND id<>? "
        "ORDER BY inspection_date DESC, id DESC LIMIT 1",
        (item_pk, voiding_id),
    ).fetchone()
    if revealed is None:
        return ""
    problem = ladder_blank_fail_error(kind, revealed["result"], revealed["notes"])
    if not problem:
        return ""
    return (
        f"Voiding this inspection would leave {item_code} standing "
        f"failed on {revealed['inspection_date']} with no defect "
        f"named; {problem} Name the defect on that inspection "
        "first, then void this one."
    )


def equipment_site(conn: Connection, site_name: str) -> Row | None:
    """The named site, respellings of its name counting as it."""
    key = identity_key(site_name)
    rows: list[Row] = conn.execute("SELECT * FROM sites").fetchall()
    for row in rows:
        if identity_key(str(row["name"])) == key:
            return row
    return None


def _parse_date(value: str) -> date | None:
    if len(value) != 10:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _validate_item(
    fields: Fields, existing_keys: set[str], own_key: str = ""
) -> tuple[list[str], dict[str, str]]:
    """All problems at once; cleaned values only when error-free."""
    errors: list[str] = []
    item_id = canonical_id(fields.get("item_id", ""))
    kind = fields.get("kind", "").strip()
    description = fields.get("description", "").strip()
    site = fields.get("site", "").strip()
    basis = fields.get("basis", "").strip()
    interval = fields.get("interval_days", "").strip()
    if not item_id:
        errors.append("item_id is required — the register is per item.")
    elif len(item_id) > 100:
        errors.append(f"item_id is too long: {len(item_id)} characters; limit 100.")
    elif identity_key(item_id) in existing_keys and identity_key(item_id) != own_key:
        errors.append(
            f"item_id {item_id} is already in the register; the same item "
            "is never registered twice — record its inspection instead."
        )
    if not kind:
        errors.append("kind is required (harness, ladder, or the kit as you name it).")
    elif len(kind) > 100:
        errors.append(f"kind is too long: {len(kind)} characters; limit 100.")
    if len(description) > 1000:
        errors.append(
            f"description is too long: {len(description)} characters; limit 1000."
        )
    if not site:
        errors.append("site is required — where the item is kept.")
    elif len(site) > 200:
        errors.append(f"site is too long: {len(site)} characters; limit 200.")
    if basis not in BASES:
        errors.append(
            "basis must be chosen: each_use (inspect before each use) or "
            "days (every N days); no inspection period is preselected."
        )
    elif basis == "days":
        if not interval:
            errors.append(
                "interval_days is required on a days basis — enter the "
                "period from the manufacturer or your company rule; the "
                "program invents no interval."
            )
        elif not 1 <= interval_days_value(interval) <= 36500:
            # Written digits read by value in any script: leading
            # zeros are padding, a superscript is not decimal, and
            # thousands of digits refuse by name instead of
            # crashing int() on the conversion limit.
            shown = interval if len(interval) <= 20 else f"{len(interval)} digits"
            errors.append(
                f"interval_days '{shown}' is not a whole number of days "
                "from 1 to 36500."
            )
    elif interval:
        errors.append(
            "interval_days was entered with basis each_use — an item "
            "inspected before each use has no day interval; clear one."
        )
    cleaned = {
        "item_id": item_id,
        "kind": kind,
        "description": description,
        "site": site,
        "basis": basis,
        "interval_days": str(interval_days_value(interval)) if basis == "days" else "",
    }
    return errors, cleaned


def inspection_fields(
    f: Fields,
) -> tuple[str, date | None, str, str, str]:
    """(when_text, when, inspector, result, notes) as typed, stripped."""
    when_text = f.get("inspection_date", "").strip()
    return (
        when_text,
        _parse_date(when_text),
        f.get("inspector", "").strip(),
        f.get("result", "").strip(),
        f.get("notes", "").strip(),
    )


def inspection_errors(
    errors: list[str],
    *,
    today: date,
    when_text: str,
    when: date | None,
    inspector: str,
    inspector_required: str,
    result: str,
    notes: str,
    fail_notes_error: str = "",
) -> list[str]:
    """Append the shared inspection field refusals, in screen order.

    The caller puts its own item refusals (not found, wrong kind,
    retired) in ``errors`` first and keeps its own wording for who
    inspected and for a failed item needing defect notes.
    """
    if when is None:
        errors.append(f"inspection_date '{when_text}' is not a YYYY-MM-DD date.")
    elif when > today:
        errors.append(
            f"inspection_date {when_text} is in the future; an "
            "inspection is recorded after it happens, nothing was saved."
        )
    if not inspector:
        errors.append(inspector_required)
    elif len(inspector) > 200:
        errors.append(f"inspector is too long: {len(inspector)} characters; limit 200.")
    if result not in ("pass", "fail"):
        errors.append(
            "result must be chosen explicitly: pass or fail; no result "
            "is preselected and nothing was saved."
        )
    elif result == "fail" and fail_notes_error and not notes:
        errors.append(fail_notes_error)
    if len(notes) > 10000:
        errors.append(f"notes are too long: {len(notes)} characters; limit 10000.")
    return errors


def corrected_inspection_date(
    f: Fields, recorded: str, today: date
) -> tuple[date | None, list[str]]:
    """The inspection date a correction stands on, and its refusals.

    An absent field keeps the recorded date (an old form); a sent
    blank is refused by name, never filled in. A mistyped date is
    correctable like the inspector name, still not in the future.
    """
    if "inspection_date" not in f:
        return _parse_date(recorded), []
    text = f.get("inspection_date", "").strip()
    if not text:
        return None, [
            "inspection_date is empty; enter it — it is never filled in for you."
        ]
    when = _parse_date(text)
    if when is None:
        return None, [f"inspection_date '{text}' is not a YYYY-MM-DD date."]
    if when > today:
        return None, [
            (
                f"inspection_date {text} is in the future; an "
                "inspection is recorded after it happens, nothing was saved."
            )
        ]
    return when, []


def corrected_inspection_result_notes(
    f: Fields,
    recorded_result: str,
    recorded_notes: str,
    *,
    fail_notes_error: str = "",
) -> tuple[str, str, list[str]]:
    """The result and notes a correction stands on, and refusals.

    An absent field keeps the recorded value (an old form); a
    sent blank result is refused by name, never filled in, and
    sent blank notes clear them. A result typed pass when the
    item failed is correctable like the inspector name, under
    the recording rules of the door it is corrected on.
    """
    errors: list[str] = []
    if "result" not in f:
        result = recorded_result
    else:
        result = f.get("result", "").strip()
        if result not in ("pass", "fail"):
            errors.append(
                "result must be chosen explicitly: pass or fail; "
                "no result is preselected and nothing was saved."
            )
            result = recorded_result
    notes = f.get("notes", "").strip() if "notes" in f else recorded_notes
    if len(notes) > 10000:
        errors.append(f"notes are too long: {len(notes)} characters; limit 10000.")
    elif result == "fail" and fail_notes_error and not notes:
        errors.append(fail_notes_error)
    return result, notes, errors


def duplicate_inspection_error(
    conn: Connection,
    item: Row,
    when: date | None,
    inspector: str,
    result: str,
    notes: str,
    exclude_id: object = None,
) -> str | None:
    """Refusal for resubmitting a standing inspection unchanged.

    The same item, date, inspector, result and notes already
    standing is one check entered twice, not two checks; a void
    record does not block recording it again. Inspector and
    notes compare by identity, so a spelling variant of the
    same entry is still the same entry. Correcting an inspector
    passes its own inspection as exclude_id, so a correction
    into another standing inspection is refused the same way.
    """
    if when is None:
        return None
    for row in conn.execute(
        "SELECT id, inspector, notes FROM equipment_inspections "
        "WHERE item_id=? AND inspection_date=? AND result=? "
        "AND void_reason=''",
        (item["id"], when.isoformat(), result),
    ):
        if exclude_id is not None and row["id"] == exclude_id:
            continue
        if identity_key(row["inspector"]) == identity_key(inspector) and (
            identity_key(row["notes"]) == identity_key(notes)
        ):
            return (
                f"That inspection of {item['item_id']} on "
                f"{when.isoformat()} by {inspector} ({result}) is "
                "already recorded; the same check is not counted "
                "twice — nothing was saved."
            )
    return None


def record_inspection(
    conn: Connection,
    item: Row,
    when: date,
    inspector: str,
    result: str,
    notes: str,
    *,
    on: date | None = None,
) -> None:
    conn.execute(
        "INSERT INTO equipment_inspections(item_id,inspection_date,"
        "inspector,result,notes) VALUES(?,?,?,?,?)",
        (item["id"], when.isoformat(), inspector, result, notes),
    )
    store.audit(
        conn,
        "equipment",
        item["item_id"],
        f"inspection {result}",
        f"{when.isoformat()} by {inspector}",
        on=on,
    )


def equipment_state(item: Row, latest: Row | None, on: date) -> tuple[str, str, bool]:
    """(state label, next due, cleared for assignment) on a date."""
    if item["retired_reason"]:
        return "retired", "", False
    if latest is None:
        return "never inspected", "before first use", False
    inspected = date.fromisoformat(latest["inspection_date"])
    if latest["result"] == "fail":
        return (
            "out of service (failed inspection)",
            "after repair and a passing inspection",
            False,
        )
    if item["basis"] == "each_use":
        if on == inspected:
            return "cleared", "before next use", True
        return "due — inspect before each use", "before next use", False
    due = inspected + timedelta(days=interval_days_value(item["interval_days"]))
    if on < due:
        return "cleared", due.isoformat(), True
    return "overdue — inspection due", due.isoformat(), False


class EquipmentBaseMixin(PageMixin):
    today_fn: Callable[[], date]

    # -- helpers ------------------------------------------------------
    def _equipment_life_error(
        self, conn: Connection, site_name: str, on_date: str, what: str
    ) -> str:
        """Site-life refusal for an item naming its site in text."""
        key = identity_key(site_name)
        rows: list[Row] = conn.execute("SELECT * FROM sites").fetchall()
        site = next(
            (row for row in rows if identity_key(str(row["name"])) == key),
            None,
        )
        return self.lifecycle_error(site, on_date, what)

    def _item(self, conn: Connection, pk: str) -> Row | None:
        row: Row | None = conn.execute(
            "SELECT * FROM equipment_items WHERE id=?", (int(pk),)
        ).fetchone()
        return row

    def _latest_inspection(
        self, conn: Connection, item_pk: int, on: date | None = None
    ) -> Row | None:
        sql = "SELECT * FROM equipment_inspections WHERE item_id=? AND void_reason=''"
        params: tuple[object, ...] = (item_pk,)
        if on is not None:
            sql += " AND inspection_date<=?"
            params = (item_pk, on.isoformat())
        row: Row | None = conn.execute(
            sql + " ORDER BY inspection_date DESC, id DESC LIMIT 1", params
        ).fetchone()
        return row

    def _open_assignment(self, conn: Connection, item_pk: int) -> Row | None:
        row: Row | None = conn.execute(
            "SELECT * FROM equipment_assignments WHERE item_id=? "
            "AND returned_date='' ORDER BY id DESC LIMIT 1",
            (item_pk,),
        ).fetchone()
        return row

    def _refuse(self, errors: list[str]) -> Response:
        return self.html(
            "Equipment",
            self.errors_block(errors) + "<p><a href='/equipment'>Equipment</a></p>",
            "400 Bad Request",
        )
