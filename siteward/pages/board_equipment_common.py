"""Shared equipment inspection-board helpers.

The electrical and tool boards record the same shape of thing:
a live item with the inspection interval the manager enters,
inspections that pass or fail, correction and withdraw/restore
with a reason. Only the names, labels, tables and extra fields
differ, so the shared wording and rendering live here once and
each board passes its own names in. Nothing here chooses an
interval, a result or any other value for the user.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import date, timedelta

from ..importing_common import identity_key
from .boards_common import share
from .common import Connection, Response, Row, esc, interval_days_errors
from .person_board_common import ReasonErrorsMixin

current_percent = share

RANK = {
    "failed": 0,
    "overdue": 1,
    "due_today": 2,
    "never": 3,
    "current": 4,
    "withdrawn": 5,
}

# (rank, next due, record, status key, status label)
BoardItem = tuple[int, str, Row, str, str]


def equipment_status(
    record: Row, latest: Row | None, today: date
) -> tuple[str, str, str]:
    """(key, label, next due) for one item as of today."""
    base = (
        date.fromisoformat(latest["inspected_date"])
        if latest is not None
        else date.fromisoformat(record["in_service_date"])
    )
    interval = int(record["interval_days"])
    try:
        due_text = (base + timedelta(days=interval)).isoformat()
    except OverflowError:
        # A record stored before the interval was refused at
        # entry still reads, so it can be corrected.
        due_text = "after 9999-12-31"
    if record["withdrawn"]:
        return "withdrawn", "withdrawn", due_text
    if latest is not None and latest["result"] == "fail":
        return "failed", "failed do-not-use", due_text
    elapsed = (today - base).days
    if latest is None:
        # Never inspected is not a state that outranks the entered
        # interval: once the interval from in-service runs out the
        # first inspection is due/overdue like any later one, or
        # the item stays silent on Today forever.
        if elapsed > interval:
            return (
                "overdue",
                f"never inspected, overdue {elapsed - interval} days",
                due_text,
            )
        if elapsed == interval:
            return "due_today", "never inspected, due today", due_text
        return "never", "never inspected", due_text
    if elapsed > interval:
        return "overdue", f"overdue {elapsed - interval} days", due_text
    if elapsed == interval:
        return "due_today", "due today", due_text
    return "current", "current", due_text


def kind_options(kinds: Mapping[str, str], selected: object = "") -> str:
    return "<option value=''>— choose —</option>" + "".join(
        f"<option value='{k}'"
        + (" selected" if selected == k else "")
        + f">{esc(label)}</option>"
        for k, label in kinds.items()
    )


def append_note(old: str, addition: str) -> str:
    return addition if not old else old + " " + addition


def equipment_sorted_board(
    rows: Sequence[Row], latest: Mapping[int, Row], today: date
) -> list[BoardItem]:
    board = []
    for r in rows:
        key, label, due = equipment_status(r, latest.get(r["id"]), today)
        board.append((RANK[key], due, r, key, label))
    board.sort(key=lambda item: (item[0], item[1], item[2]["id"]))
    return board


def equipment_summary(label: str, board: Sequence[BoardItem]) -> str:
    live = [item for item in board if item[3] != "withdrawn"]

    def count(key: str) -> int:
        return sum(1 for item in live if item[3] == key)

    return (
        f"<div class='card'><b>{label} {len(live)}</b> · "
        f"current: {count('current')} · "
        f"due today: {count('due_today')} · "
        f"overdue: {count('overdue')} · "
        f"failed do-not-use: {count('failed')} · "
        f"never inspected: {count('never')} · "
        f"current share: "
        f"{current_percent(count('current'), len(live))}</div>"
    )


def equipment_last_text(latest: Mapping[int, Row], record: Row) -> str:
    last = latest.get(record["id"])
    return (
        f"{esc(last['inspected_date'])} {esc(last['result'])}"
        if last is not None
        else "—"
    )


def equipment_reason_form(form: str, title: str, inspection_pk: object = "") -> str:
    hidden = (
        f"<input type='hidden' name='inspection_pk' value='{inspection_pk}'>"
        if inspection_pk != ""
        else ""
    )
    return (
        "<form method='post' class='card'>"
        f"<h2>{esc(title)}</h2><input type='hidden' name='form' "
        f"value='{form}'>" + hidden + "<label>Reason</label>"
        "<input name='reason'><label>By whom</label>"
        "<input name='actor'><label>Date</label>"
        "<input name='event_date' placeholder='YYYY-MM-DD'>"
        f"<button>{esc(title)}</button></form>"
    )


def equipment_correct_form(
    record: Row,
    *,
    kinds: Mapping[str, str],
    fields: Sequence[str],
    title: str,
) -> str:
    options = kind_options(kinds, record["kind"])
    inputs = f"<label>kind</label><select name='kind'>{options}</select>"
    for key in fields[1:]:
        inputs += f"<label>{key}</label><input name='{key}' value='{esc(record[key])}'>"
    return (
        "<form method='post' class='card'>"
        f"<h2>{title}</h2>"
        "<input type='hidden' name='form' value='correct'>"
        + inputs
        + "<label>Reason</label><input name='reason'>"
        "<label>By whom</label><input name='actor'>"
        "<label>Date</label><input name='event_date' "
        "placeholder='YYYY-MM-DD'>"
        f"<button>{title}</button></form>"
    )


def equipment_inspect_form(extra_html: str = "") -> str:
    return (
        "<form method='post' class='card'>"
        "<h2>Record inspection</h2>"
        "<input type='hidden' name='form' value='inspect'>"
        "<label>Inspection ID</label><input name='inspection_id'>"
        "<label>Inspected date</label><input name='inspected_date' "
        "placeholder='YYYY-MM-DD'>"
        "<label>Inspector</label><input name='inspector'>"
        "<label>Result</label><select name='result'>"
        "<option value=''>— choose —</option>"
        "<option value='pass'>pass</option>"
        "<option value='fail'>fail</option></select>"
        + extra_html
        + "<label>Defect (required on fail)</label><input name='defect'>"
        "<label>Notes</label><input name='notes'>"
        "<button>Record inspection</button></form>"
    )


def equipment_inspection_correct_form(r: Row, extra_inputs: str = "") -> str:
    result_options = kind_options({"pass": "pass", "fail": "fail"}, r["result"])
    inputs = (
        f"<input type='hidden' name='inspection_pk' value='{r['id']}'>"
        "<label>inspected_date</label>"
        f"<input name='inspected_date' value='{esc(r['inspected_date'])}'>"
        "<label>inspector</label>"
        f"<input name='inspector' value='{esc(r['inspector'])}'>"
        f"<label>result</label><select name='result'>{result_options}</select>"
        + extra_inputs
        + "<label>defect</label>"
        f"<input name='defect' value='{esc(r['defect'])}'>"
        "<label>notes</label>"
        f"<input name='notes' value='{esc(r['notes'])}'>"
    )
    return (
        "<form method='post' class='card'>"
        f"<h2>Correct inspection {esc(r['inspection_id'])}</h2>"
        "<input type='hidden' name='form' value='correct_inspection'>"
        + inputs
        + "<label>Reason</label><input name='reason'>"
        "<label>By whom</label><input name='actor'>"
        "<label>Date</label><input name='event_date' "
        "placeholder='YYYY-MM-DD'>"
        "<button>Correct inspection</button></form>"
    )


def equipment_detail_suffix(
    record: Row,
    label: str,
    due: str,
    inspections: Sequence[Row],
    guard_states: Mapping[str, str] | None,
) -> str:
    body = (
        f"In service: {esc(record['in_service_date'])} · "
        f"inspection interval: {esc(record['interval_days'])} days "
        f"({esc(record['interval_basis'])}, decided by "
        f"{esc(record['decided_by'])})<br>"
        f"Status: {esc(label)} · next due: {esc(due)}</p>"
    )
    if record["notes"]:
        body += f"<p>Notes: {esc(record['notes'])}</p>"
    if record["correction_note"]:
        body += f"<p>History: {esc(record['correction_note'])}</p>"
    rows_html = ""
    for r in inspections:
        state = "withdrawn" if r["withdrawn"] else r["result"]
        guard_cell = (
            f"<td>{esc(guard_states.get(r['guard_state'], r['guard_state']))}</td>"
            if guard_states is not None
            else ""
        )
        rows_html += (
            f"<tr><td>{esc(r['inspection_id'])}</td>"
            f"<td>{esc(r['inspected_date'])}</td>"
            f"<td>{esc(r['inspector'])}</td>"
            f"<td>{esc(state)}</td>" + guard_cell + f"<td>{esc(r['defect'])}</td>"
            f"<td>{esc(r['notes'])}</td></tr>"
        )
        if r["correction_note"]:
            colspan = "7" if guard_states is not None else "6"
            rows_html += (
                f"<tr><td colspan='{colspan}'>History: "
                f"{esc(r['correction_note'])}</td></tr>"
            )
    guard_header = "<th>Guard</th>" if guard_states is not None else ""
    body += (
        "<h2>Inspections</h2><table><tr><th>ID</th><th>Date</th>"
        "<th>Inspector</th><th>Result</th>" + guard_header + "<th>Defect</th>"
        "<th>Notes</th></tr>" + rows_html + "</table>"
    )
    return body


def equipment_detail_forms(
    record: Row,
    inspections: Sequence[Row],
    *,
    subject: str,
    inspect_form: str,
    correct_form: str,
    reason_form: Callable[..., str],
    inspection_correct_form: Callable[[Row], str],
) -> str:
    if record["withdrawn"]:
        return f"<p>Withdrawn: {esc(record['withdraw_reason'])}</p>" + reason_form(
            "restore", f"Restore {subject}"
        )
    body = inspect_form
    body += correct_form
    body += reason_form("withdraw", f"Withdraw {subject}")
    for r in inspections:
        if r["withdrawn"]:
            body += reason_form(
                "restore_inspection",
                f"Restore inspection {r['inspection_id']}",
                r["id"],
            )
        else:
            body += inspection_correct_form(r)
            body += reason_form(
                "withdraw_inspection",
                f"Withdraw inspection {r['inspection_id']}",
                r["id"],
            )
    return body


class EquipmentBoardCommonMixin(ReasonErrorsMixin):
    """Validation and refusal wording both equipment boards share."""

    def _equipment_refusal(
        self,
        record: Row,
        errors: list[str],
        *,
        title: str,
        href: str,
        back_label: str,
    ) -> Response:
        return self.html(
            title,
            self.errors_block(errors)
            + "<p>nothing was stored.</p>"
            + f"<p><a href='{href}'>{back_label}</a></p>",
        )

    def _equipment_field_errors(
        self,
        values: dict[str, str],
        *,
        required: Sequence[str],
        kinds: Mapping[str, str],
        kind_phrase: str,
    ) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in required
            if not values[k]
        ]
        if values["kind"] not in kinds:
            errors.append(
                f"kind is not chosen; choose the {kind_phrase} — "
                "it is never chosen for you."
            )
        interval = values["interval_days"]
        if not interval:
            errors.append(
                "interval_days is empty; enter the inspection "
                "interval in days you decided — it is never "
                "filled in for you."
            )
        else:
            errors += interval_days_errors(
                interval,
                values["in_service_date"],
                "interval_days",
                "next due date",
                "",
            )
        if values["in_service_date"] and not self.valid_date(values["in_service_date"]):
            errors.append(
                f"in_service_date '{values['in_service_date']}' is "
                "not a valid YYYY-MM-DD date."
            )
        future = self.future_event_date_error(
            values["in_service_date"], "in_service_date"
        )
        if future:
            errors.append(future)
        return errors

    def _equipment_in_service_errors(
        self,
        conn: Connection,
        record: Row,
        in_service_date: str,
        *,
        table: str,
        fk: str,
        subject: str,
    ) -> list[str]:
        # An inspection cannot stand before the item entered
        # service: moving in_service_date past a recorded
        # inspection (withdrawn ones restore) would leave it in
        # a period the item was not in, although recording it
        # then is refused.
        if not self.valid_date(in_service_date):
            return []
        row = conn.execute(
            f"SELECT inspection_id, inspected_date FROM {table} "
            f"WHERE {fk}=? AND inspected_date<? "
            "ORDER BY inspected_date, id LIMIT 1",
            (record["id"], in_service_date),
        ).fetchone()
        if row is None:
            return []
        return [
            (
                f"in_service_date {in_service_date} is after inspection "
                f"{row[0]} inspected {row[1]}; an inspection cannot "
                f"stand before the {subject} entered service — "
                "nothing was stored."
            )
        ]

    def _equipment_inspect_errors(
        self,
        conn: Connection,
        record: Row,
        values: dict[str, str],
        *,
        table: str,
        fk: str,
        subject: str,
        extra_errors_fn: Callable[[], list[str]] | None = None,
        exclude_pk: object = None,
    ) -> list[str]:
        errors = []
        if not values["inspector"]:
            errors.append(
                "inspector is empty; enter who inspected — it is "
                "never filled in for you."
            )
        inspected = values["inspected_date"]
        if not inspected:
            errors.append(
                "inspected_date is empty; enter it — it is never filled in for you."
            )
        elif not self.valid_date(inspected):
            errors.append(
                f"inspected_date '{inspected}' is not a valid YYYY-MM-DD date."
            )
        else:
            if inspected < record["in_service_date"]:
                errors.append(
                    f"inspected_date {inspected} is before the "
                    f"in-service date {record['in_service_date']}."
                )
            if inspected > self.today_fn().isoformat():
                errors.append(
                    f"inspected_date {inspected} is after today "
                    f"{self.today_fn().isoformat()}; an inspection "
                    "is recorded when it happens."
                )
        if values["result"] not in ("pass", "fail"):
            errors.append(
                "result is not chosen; choose pass or fail as "
                "found — it is never chosen for you."
            )
        if extra_errors_fn is not None:
            errors += extra_errors_fn()
        if values["result"] == "fail" and not values["defect"]:
            errors.append(
                "defect is empty; a failed inspection names the "
                "defect — it is never filled in for you."
            )
        if values["result"] == "pass" and values["defect"]:
            errors.append(
                "defect is filled in on a pass; record the defect "
                "on a failed inspection instead."
            )
        if inspected and values["inspector"]:
            # The same inspector respelled (case, whitespace runs)
            # is the same person, never a second inspection.
            wanted = identity_key(values["inspector"])
            for row in conn.execute(
                f"SELECT id, inspection_id, inspector FROM {table} "
                f"WHERE {fk}=? AND inspected_date=? AND withdrawn=0",
                (record["id"], inspected),
            ):
                if row[0] == exclude_pk:
                    continue
                if identity_key(row[2]) == wanted:
                    errors.append(
                        f"{values['inspector']} already has a live "
                        f"inspection of this {subject} on {inspected} "
                        f"({row[1]}); correct that inspection instead."
                    )
                    break
        return errors
