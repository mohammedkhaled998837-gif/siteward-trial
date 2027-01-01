"""Visitor induction actions: validation, detail, correction,
withdraw/restore and CSV export.  Split from visitor_induction.py
by job; VisitorInductionMixin inherits this.
"""

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    interval_days_errors,
)
from .visitor_induction_correct import (
    FIELDS,
    VisitorInductionCorrectMixin,
    identity_key,
    record_status,
    valid_through,
)

__all__ = [
    "FIELDS",
    "VisitorInductionActionsMixin",
    "identity_key",
    "record_status",
    "valid_through",
]


class VisitorInductionActionsMixin(VisitorInductionCorrectMixin):
    # VisitorInductionMixin provides these; declared for the checker.
    def _induction(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _induction_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _induction_life_error(
        self,
        conn: Connection,
        site_id: int,
        day: str,
        what: str = "visitor induction",
    ) -> str:
        """Refusal when an induction moment falls outside site life."""
        site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        return self.lifecycle_error(site, day, what)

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
        # One visitor has one live induction at a site, however
        # the name is respelled: create, correct and restore all
        # compare by identity, and a withdrawn record does not
        # block re-recording.
        for row in conn.execute(
            "SELECT id, induction_id, visitor_name "
            "FROM visitor_inductions "
            "WHERE site_id=? AND withdrawn=0 ORDER BY id",
            (site_id,),
        ):
            if row["id"] == exclude_pk:
                continue
            if identity_key(str(row["visitor_name"] or "")) == identity_key(
                visitor_name
            ):
                return [
                    (
                        f"{visitor_name} already has a live visitor "
                        f"induction at this site ({row['induction_id']}); "
                        "correct that record or withdraw it first — "
                        "nothing was stored."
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
            body += self._induction_correct_form(conn, record)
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

    def _induction_correct_form(self, conn: Connection, record: Row) -> str:
        inputs = (
            "<label>site</label><select name='site_id'>"
            + self.site_options(conn, record["site_id"])
            + "</select>"
        )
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
