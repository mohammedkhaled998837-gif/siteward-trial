"""Visitor induction actions: validation, detail, correction,
withdraw/restore and CSV export.  Split from visitor_induction.py
by job; VisitorInductionMixin inherits this.
"""

import csv
import io
from datetime import date, timedelta

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    interval_days_errors,
    interval_days_value,
)
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

FIELDS = (
    "visitor_name",
    "organisation",
    "host_name",
    "inductor",
    "induction_date",
    "topics",
    "escort",
    "acknowledgement",
    "ack_date",
    "ack_method",
    "validity_days",
    "notes",
)


def valid_through(record: Row) -> str:
    start = date.fromisoformat(record["induction_date"])
    try:
        return (start + timedelta(days=int(record["validity_days"]))).isoformat()
    except OverflowError:
        # Stored before the written-validity refusal: the record
        # must still read so it can be corrected, not crash.
        return "after 9999-12-31"


def record_status(record: Row, today: date) -> str:
    if record["withdrawn"]:
        return "withdrawn"
    if record["acknowledgement"] != "acknowledged":
        return "pending acknowledgement"
    through = valid_through(record)
    if through.startswith("after "):
        return "acknowledged"
    overdue = (today - date.fromisoformat(through)).days
    if overdue > 0:
        return f"expired {overdue} days ago"
    return "acknowledged"


class VisitorInductionActionsMixin(ReasonErrorsMixin):
    # VisitorInductionMixin provides these; declared for the checker.
    def _induction(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _induction_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    @staticmethod
    def _induction_values(f: Fields) -> dict[str, str]:
        return {k: f.get(k, "").strip() for k in FIELDS}

    def _induction_value_errors(self, values: dict[str, str]) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "visitor_name",
                "organisation",
                "host_name",
                "inductor",
                "induction_date",
                "topics",
            )
            if not values[k]
        ]
        if values["induction_date"] and not self.valid_date(values["induction_date"]):
            errors.append(
                f"induction_date '{values['induction_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif future := self.future_event_date_error(
            values["induction_date"], "induction_date"
        ):
            errors.append(future)
        if values["escort"] not in ("escorted", "unescorted"):
            errors.append(
                "escort is not chosen; choose escorted or unescorted "
                "— it is never chosen for you."
            )
        # Shared interval reading: leading zeros are padding, zero
        # in any script and a superscript refuse by name, and a
        # validity putting valid-through past the calendar refuses
        # instead of bricking every page that reads the record.
        errors += interval_days_errors(
            values["validity_days"],
            values["induction_date"],
            "validity_days",
            "valid-through date",
            " for this induction",
        )
        ack = values["acknowledgement"]
        if ack not in ("acknowledged", "not_acknowledged"):
            errors.append(
                "acknowledgement is not chosen; choose acknowledged "
                "or not_acknowledged — it is never chosen for you."
            )
        elif ack == "acknowledged":
            errors += [
                f"{k} is empty; an acknowledged record needs it — "
                "it is never filled in for you."
                for k in ("ack_date", "ack_method")
                if not values[k]
            ]
            if values["ack_date"] and not self.valid_date(values["ack_date"]):
                errors.append(
                    f"ack_date '{values['ack_date']}' is not a valid YYYY-MM-DD date."
                )
            elif future := self.future_event_date_error(values["ack_date"], "ack_date"):
                errors.append(future)
            elif (
                values["ack_date"]
                and self.valid_date(values["induction_date"])
                and values["ack_date"] < values["induction_date"]
            ):
                errors.append(
                    f"ack_date {values['ack_date']} is before the "
                    f"induction date {values['induction_date']}; an "
                    "acknowledgement cannot predate the induction."
                )
        else:
            carried = [k for k in ("ack_date", "ack_method") if values[k]]
            if carried:
                errors.append(
                    "not_acknowledged record carries "
                    + " and ".join(carried)
                    + "; clear it, or record the acknowledgement as "
                    "acknowledged with its date and method."
                )
        return errors

    def _induction_duplicate_errors(
        self,
        conn: Connection,
        site_id: object,
        visitor_name: str,
        exclude_pk: object = None,
    ) -> list[str]:
        row = conn.execute(
            "SELECT induction_id FROM visitor_inductions "
            "WHERE site_id=? AND lower(visitor_name)=lower(?) "
            "AND withdrawn=0 AND id IS NOT ?",
            (site_id, visitor_name, exclude_pk),
        ).fetchone()
        if row:
            return [
                (
                    f"{visitor_name} already has a live visitor "
                    f"induction at this site ({row[0]}); correct that "
                    "record or withdraw it first — nothing was stored."
                )
            ]
        return []

    @staticmethod
    def _induction_note(old: str, addition: str) -> str:
        return addition if not old else old + " " + addition

    def _induction_refusal(self, record: Row, errors: list[str]) -> Response:
        return self.html(
            "Visitor induction",
            self.errors_block(errors)
            + f"<p><a href='/visitor-inductions/{record['id']}'>"
            "Back to record</a></p>",
        )

    # -- detail -----------------------------------------------------------
    def visitor_induction_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        record = self._induction(conn, pk)
        if record is None:
            return self.html("Visitor induction", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._induction_record_action(conn, record, f)
        today = self.today_fn()
        body = (
            f"<h1>{esc(record['induction_id'])} — visitor induction</h1>"
            "<p><a href='/visitor-inductions'>All visitor inductions</a></p>"
            f"<p>Visitor: {esc(record['visitor_name'])} · "
            f"organisation: {esc(record['organisation'])} · "
            f"site: {esc(record['site_name'])}<br>"
            f"Host: {esc(record['host_name'])} · inductor: "
            f"{esc(record['inductor'])} · induction date: "
            f"{esc(record['induction_date'])}<br>"
            f"Topics: {esc(record['topics'])}<br>"
            f"Escort: {esc(record['escort'])} · acknowledgement: "
            f"{esc(record['acknowledgement'])}"
            + (
                f" on {esc(record['ack_date'])} by {esc(record['ack_method'])}"
                if record["acknowledgement"] == "acknowledged"
                else ""
            )
            + f"<br>Validity: {esc(record['validity_days'])} days, "
            f"valid through {valid_through(record)} · status: "
            f"{record_status(record, today)}</p>"
        )
        if record["notes"]:
            body += f"<p>Notes: {esc(record['notes'])}</p>"
        if record["correction_note"]:
            body += f"<p>History: {esc(record['correction_note'])}</p>"
        if record["withdrawn"]:
            body += (
                f"<p>Withdrawn: {esc(record['withdraw_reason'])}</p>"
                + self._induction_action_form("restore", "Restore record")
            )
        else:
            body += self._induction_correct_form(record)
            body += self._induction_action_form("withdraw", "Withdraw record")
        return self.html(f"{record['induction_id']} — visitor induction", body)

    @staticmethod
    def _induction_action_form(form: str, title: str) -> str:
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2><input type='hidden' name='form' "
            f"value='{form}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>By whom</label><input name='actor'>"
            "<label>Date</label><input name='event_date' "
            "placeholder='YYYY-MM-DD'>"
            f"<button>{title}</button></form>"
        )

    def _induction_correct_form(self, record: Row) -> str:
        inputs = ""
        for key in FIELDS:
            inputs += (
                f"<label>{key}</label><input name='{key}' value='{esc(record[key])}'>"
            )
        return (
            "<form method='post' class='card'><h2>Correct record</h2>"
            "<input type='hidden' name='form' value='correct'>"
            + inputs
            + "<label>Reason</label><input name='reason'>"
            "<label>By whom</label><input name='actor'>"
            "<label>Date</label><input name='event_date' "
            "placeholder='YYYY-MM-DD'>"
            "<button>Correct record</button></form>"
        )

    def _induction_record_action(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        form = f.get("form", "")
        if form == "correct":
            return self._induction_record_correct(conn, record, f)
        if form in ("withdraw", "restore"):
            return self._induction_record_withdraw(conn, record, f, form)
        return self._induction_refusal(record, [f"form '{form}' is not known."])

    def _induction_record_correct(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        if record["withdrawn"]:
            return self._induction_refusal(
                record,
                ["this record is withdrawn; restore it before correcting."],
            )
        values = self._induction_values(f)
        errors = self._reason_errors(f) + self._induction_value_errors(values)
        errors += self._induction_duplicate_errors(
            conn, record["site_id"], values["visitor_name"], record["id"]
        )
        if errors:
            return self._induction_refusal(record, errors)
        changes = "; ".join(
            f"{k} {record[k]} -> {values[k]}"
            for k in FIELDS
            if str(record[k]) != values[k]
        )
        note = self._induction_note(
            record["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}"
            + (f" ({changes})" if changes else " (no field changed)"),
        )
        conn.execute(
            "UPDATE visitor_inductions SET visitor_name=?, "
            "organisation=?, host_name=?, inductor=?, "
            "induction_date=?, topics=?, escort=?, "
            "acknowledgement=?, ack_date=?, ack_method=?, "
            "validity_days=?, notes=?, correction_note=? WHERE id=?",
            (
                values["visitor_name"],
                values["organisation"],
                values["host_name"],
                values["inductor"],
                values["induction_date"],
                values["topics"],
                values["escort"],
                values["acknowledgement"],
                values["ack_date"],
                values["ack_method"],
                interval_days_value(values["validity_days"]),
                values["notes"],
                note,
                record["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/visitor-inductions/{record['id']}")

    def _induction_record_withdraw(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        errors = self._reason_errors(f)
        if form == "withdraw" and record["withdrawn"]:
            errors.append("this record is already withdrawn.")
        if form == "restore" and not record["withdrawn"]:
            errors.append("this record is not withdrawn.")
        if form == "restore" and record["withdrawn"]:
            errors += self._induction_duplicate_errors(
                conn, record["site_id"], record["visitor_name"], record["id"]
            )
        if errors:
            return self._induction_refusal(record, errors)
        note = self._induction_note(
            record["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE visitor_inductions SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, record["id"]),
            )
        else:
            conn.execute(
                "UPDATE visitor_inductions SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, record["id"]),
            )
        conn.commit()
        return self.redirect(f"/visitor-inductions/{record['id']}")

    # -- export -----------------------------------------------------------
    def visitor_inductions_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "induction_id",
                "site",
                "visitor_name",
                "organisation",
                "host_name",
                "inductor",
                "induction_date",
                "topics",
                "escort",
                "acknowledgement",
                "ack_date",
                "ack_method",
                "validity_days",
                "valid_through",
                "status",
            ]
        )
        for r in self._induction_rows(conn):
            writer.writerow(
                [
                    csv_cell(r["induction_id"]),
                    csv_cell(r["site_name"]),
                    csv_cell(r["visitor_name"]),
                    csv_cell(r["organisation"]),
                    csv_cell(r["host_name"]),
                    csv_cell(r["inductor"]),
                    r["induction_date"],
                    csv_cell(r["topics"]),
                    r["escort"],
                    r["acknowledgement"],
                    r["ack_date"],
                    csv_cell(r["ack_method"]),
                    r["validity_days"],
                    valid_through(r),
                    record_status(r, today),
                ]
            )
        return self.download("visitor-inductions.csv", out.getvalue())
