"""Visitor entry detail actions: sign-out, reopen, correction,
withdraw/restore and CSV export.  Split from visitors.py by job;
VisitorsMixin inherits this.
"""

from .common import (
    MOMENT_FMT,
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    moment,
    reason_actor_form,
)
from .visitors_actions_correct import VisitorsActionsCorrectMixin
from .visitors_actions_correct import _status as _status

_FMT = MOMENT_FMT
_moment = moment


class VisitorsActionsMixin(VisitorsActionsCorrectMixin):
    def _visitor(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _visitor_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _overlapping_visit(
        self,
        conn: Connection,
        person: str,
        start_text: str,
        end_text: str,
        exclude_pk: object = 0,
    ) -> Row | None:
        raise NotImplementedError

    def lifecycle_error(self, site: Row | None, on_date: str, what: str) -> str:
        raise NotImplementedError

    # -- detail + actions -----------------------------------------------
    def visitor_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        entry = self._visitor(conn, pk)
        if entry is None:
            return self.html("Visitor entry", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._visitor_action(conn, entry, f)
        body = (
            f"<h1>{esc(entry['entry_id'])} — {esc(entry['person_name'])}</h1>"
            f"<p>{esc(entry['kind'])} · {esc(entry['company'])} · "
            f"Site: {esc(entry['site_name'])} · Host: {esc(entry['host'])}<br>"
            f"Purpose / area: {esc(entry['purpose'])}<br>"
            f"In: {esc(entry['entry_at'])} · expected out: "
            f"{esc(entry['expected_departure'])} · out: "
            f"{esc(entry['departed_at'] or 'not signed out')}<br>"
            f"Induction confirmed by {esc(entry['induction_by'])}<br>"
            f"Status: <b>{_status(entry)}</b>"
            + (f" ({esc(entry['withdraw_reason'])})" if entry["withdrawn"] else "")
            + "</p>"
            + (f"<p>{esc(entry['notes'])}</p>" if entry["notes"] else "")
            + (
                f"<p>{esc(entry['correction_note'])}</p>"
                if entry["correction_note"]
                else ""
            )
            + "<p><a href='/visitors'>All visitors &amp; contractors</a></p>"
        )
        if entry["withdrawn"]:
            body += self._visitor_form(
                "restore", "Restore entry", ("reason", "actor", "event_date")
            )
        elif not entry["departed_at"]:
            body += (
                "<form method='post' class='card'><h2>Sign out</h2>"
                "<input type='hidden' name='form' value='sign_out'>"
                "<label>Departure time (YYYY-MM-DD HH:MM)</label>"
                "<input name='departed_at'>"
                "<label>Recorded by</label><input name='actor'>"
                "<button>Sign out</button></form>"
                + self._visitor_correct_form(entry)
                + self._visitor_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        else:
            body += (
                self._visitor_correct_form(entry)
                + self._visitor_form(
                    "reopen", "Reopen sign-out", ("reason", "actor", "event_date")
                )
                + self._visitor_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        return self.html(f"{entry['entry_id']} — visitor entry", body)

    @staticmethod
    def _visitor_form(form: str, title: str, fields: tuple[str, ...]) -> str:
        return reason_actor_form(form, title, fields)

    @staticmethod
    def _visitor_correct_form(entry: Row) -> str:
        return (
            "<form method='post' class='card'>"
            "<h2>Correct name / kind / company / host / expected "
            "departure / entry time</h2>"
            "<input type='hidden' name='form' value='correct'>"
            "<label>Person name</label>"
            f"<input name='person_name' value='{esc(entry['person_name'])}'>"
            "<label>Kind (visitor or contractor)</label>"
            f"<input name='kind' value='{esc(entry['kind'])}'>"
            "<label>Company</label>"
            f"<input name='company' value='{esc(entry['company'])}'>"
            "<label>Entry time (YYYY-MM-DD HH:MM)</label>"
            f"<input name='entry_at' value='{esc(entry['entry_at'])}'>"
            "<label>Host</label>"
            f"<input name='host' value='{esc(entry['host'])}'>"
            "<label>Purpose / area</label>"
            f"<input name='purpose' value='{esc(entry['purpose'])}'>"
            "<label>Expected departure (YYYY-MM-DD HH:MM)</label>"
            f"<input name='expected_departure' "
            f"value='{esc(entry['expected_departure'])}'>"
            "<label>Induction confirmed by</label>"
            f"<input name='induction_by' value='{esc(entry['induction_by'])}'>"
            + (
                "<label>Departure time (YYYY-MM-DD HH:MM)</label>"
                f"<input name='departed_at' value='{esc(entry['departed_at'])}'>"
                "<label>Departure recorded by</label>"
                f"<input name='departed_by' value='{esc(entry['departed_by'])}'>"
                if entry["departed_at"]
                else ""
            )
            + "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            "<button>Correct</button></form>"
        )

    def _visitor_refusal(self, entry: Row, errors: list[str]) -> Response:
        return self.html(
            "Visitor entry",
            self.errors_block(errors)
            + f"<p><a href='/visitors/{entry['id']}'>Back to entry</a></p>",
        )

    def _visitor_action(self, conn: Connection, entry: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "restore":
            return self._visitor_restore(conn, entry, f)
        if entry["withdrawn"]:
            return self._visitor_refusal(
                entry,
                [
                    (
                        f"Entry {entry['entry_id']} is withdrawn "
                        f"({entry['withdraw_reason']}); restore it before "
                        "signing out or correcting it."
                    )
                ],
            )
        if form == "sign_out":
            return self._visitor_sign_out(conn, entry, f)
        if form == "reopen":
            return self._visitor_reopen(conn, entry, f)
        if form == "correct":
            return self._visitor_correct(conn, entry, f)
        if form == "withdraw":
            return self._visitor_withdraw(conn, entry, f)
        return self._visitor_refusal(entry, [f"Unknown form '{form}'."])

    def _visitor_sign_out(self, conn: Connection, entry: Row, f: Fields) -> Response:
        departed_text = f.get("departed_at", "").strip()
        actor = f.get("actor", "").strip()
        errors = []
        if entry["departed_at"]:
            errors.append(
                f"{entry['person_name']} already signed out at "
                f"{entry['departed_at']}; reopen the sign-out with a "
                "reason before signing out again."
            )
        departed = _moment(departed_text) if departed_text else None
        if not departed_text:
            errors.append(
                "departed_at is empty; enter it — it is never filled in for you."
            )
        elif departed is None:
            errors.append(
                f"departed_at '{departed_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        if departed is not None:
            future = self.future_event_date_error(departed_text[:10], "departed_at")
            if future:
                errors.append(future)
            # The departure is an actual event at the site, so the
            # same site-life rule as recording the entry applies:
            # a sign-out dated after the site closed (the visitor
            # still on site at closure) is refused by name, and
            # the entry stays on site until the actual last day
            # is entered.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, departed_text[:10], "visitor sign-out")
            if problem:
                errors.append(problem)
        entered = _moment(entry["entry_at"])
        if departed is not None and entered is not None and departed < entered:
            errors.append(
                f"departed_at {departed_text} is before entry_at "
                f"{entry['entry_at']}; check the sign-out time."
            )
        if not actor:
            errors.append("actor is empty; enter it — it is never filled in for you.")
        if errors:
            return self._visitor_refusal(entry, errors)
        conn.execute(
            "UPDATE visitor_entries SET departed_at=?, departed_by=? WHERE id=?",
            (departed_text, actor, entry["id"]),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    def _visitor_reopen(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["departed_at"]:
            errors.append(
                f"{entry['person_name']} has not signed out; there is "
                "no sign-out to reopen."
            )
        # Reopening puts the visitor back on site on the entered
        # day, so the same site-life rule as signing out applies:
        # a reopening dated after the site closed is refused by
        # name and the recorded departure stands.
        event_date = f.get("event_date", "").strip()
        if event_date and self.valid_date(event_date):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, event_date, "visitor sign-out reopening"
            )
            if problem:
                errors.append(problem)
        present = self._overlapping_visit(
            conn, entry["person_name"], entry["entry_at"], "", entry["id"]
        )
        if present is not None:
            errors.append(
                f"{present['person_name']} is already on site at "
                f"{present['site_name']} under entry "
                f"{present['entry_id']} since {present['entry_at']}; "
                "reopening this sign-out would put one person on "
                "site at two sites at once and count them twice."
            )
        if errors:
            return self._visitor_refusal(entry, errors)
        note = (
            f"Sign-out {entry['departed_at']} reopened: "
            f"{f['reason'].strip()} ({f['actor'].strip()}, "
            f"{f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE visitor_entries SET departed_at='', departed_by='', "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (note, note, entry["id"]),
        )
        return self.redirect(f"/visitors/{entry['id']}")
