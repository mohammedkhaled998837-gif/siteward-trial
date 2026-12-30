"""Visitor entry detail actions: sign-out, reopen, correction,
withdraw/restore and CSV export.  Split from visitors.py by job;
VisitorsMixin inherits this.
"""

import csv
import io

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
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

_FMT = MOMENT_FMT
_moment = moment


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "departed" if entry["departed_at"] else "on site"


class VisitorsActionsMixin(ReasonErrorsMixin):
    # VisitorsMixin provides these; declared for the type checker.
    def _visitor(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _visitor_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _already_on_site(
        self, conn: Connection, site_id: str, person: str, exclude_pk: object = 0
    ) -> Row | None:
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
                "<form method='post' class='card'>"
                "<h2>Correct host / expected departure</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Host</label>"
                f"<input name='host' value='{esc(entry['host'])}'>"
                "<label>Expected departure (YYYY-MM-DD HH:MM)</label>"
                f"<input name='expected_departure' "
                f"value='{esc(entry['expected_departure'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                + self._visitor_form(
                    "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
                )
            )
        else:
            body += self._visitor_form(
                "reopen", "Reopen sign-out", ("reason", "actor", "event_date")
            ) + self._visitor_form(
                "withdraw", "Withdraw entry", ("reason", "actor", "event_date")
            )
        return self.html(f"{entry['entry_id']} — visitor entry", body)

    @staticmethod
    def _visitor_form(form: str, title: str, fields: tuple[str, ...]) -> str:
        return reason_actor_form(form, title, fields)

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
        present = self._already_on_site(
            conn, str(entry["site_id"]), entry["person_name"], entry["id"]
        )
        if present is not None:
            errors.append(
                f"{present['person_name']} is already on site under "
                f"entry {present['entry_id']}; reopening this "
                "sign-out would count one person twice."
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

    def _visitor_correct(self, conn: Connection, entry: Row, f: Fields) -> Response:
        host = f.get("host", "").strip()
        expected_text = f.get("expected_departure", "").strip()
        errors = self._reason_errors(f)
        if entry["departed_at"]:
            errors.append(
                f"{entry['person_name']} already signed out at "
                f"{entry['departed_at']}; reopen the sign-out before "
                "correcting the expected departure."
            )
        if not host:
            errors.append("host is empty; enter it — it is never filled in for you.")
        expected = _moment(expected_text) if expected_text else None
        if not expected_text:
            errors.append(
                "expected_departure is empty; enter it — it is never filled in for you."
            )
        elif expected is None:
            errors.append(
                f"expected_departure '{expected_text}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        entered = _moment(entry["entry_at"])
        if expected is not None and entered is not None and expected <= entered:
            errors.append(
                f"expected_departure {expected_text} is not after "
                f"entry_at {entry['entry_at']}."
            )
        if errors:
            return self._visitor_refusal(entry, errors)
        changes = []
        if host != entry["host"]:
            changes.append(f"host {entry['host']} -> {host}")
        if expected_text != entry["expected_departure"]:
            changes.append(
                f"expected_departure {entry['expected_departure']} -> {expected_text}"
            )
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE visitor_entries SET host=?, expected_departure=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (host, expected_text, note, note, entry["id"]),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    def _visitor_withdraw(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._visitor_refusal(entry, errors)
        conn.execute(
            "UPDATE visitor_entries SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                entry["id"],
            ),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    def _visitor_restore(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["withdrawn"]:
            errors.append(f"Entry {entry['entry_id']} is not withdrawn.")
        if not entry["departed_at"]:
            present = self._already_on_site(
                conn, str(entry["site_id"]), entry["person_name"], entry["id"]
            )
            if present is not None:
                errors.append(
                    f"{present['person_name']} is already on site "
                    f"under entry {present['entry_id']}; restoring "
                    "this entry would count one person twice."
                )
        if errors:
            return self._visitor_refusal(entry, errors)
        conn.execute(
            "UPDATE visitor_entries SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (entry["id"],),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    # -- export -----------------------------------------------------------
    def visitors_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "entry_id",
                "site",
                "person_name",
                "kind",
                "company",
                "host",
                "purpose",
                "entry_at",
                "expected_departure",
                "departed_at",
                "departed_by",
                "induction_confirmed_by",
                "status",
                "notes",
            ]
        )
        for r in reversed(self._visitor_rows(conn)):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["entry_id"],
                        r["site_name"],
                        r["person_name"],
                        r["kind"],
                        r["company"],
                        r["host"],
                        r["purpose"],
                        r["entry_at"],
                        r["expected_departure"],
                        r["departed_at"],
                        r["departed_by"],
                        r["induction_by"],
                        _status(r),
                        r["notes"],
                    )
                ]
            )
        return self.download("visitors.csv", out.getvalue())
