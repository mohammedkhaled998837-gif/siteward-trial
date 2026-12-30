"""Subcontractor orientation actions: correct / withdraw /
restore the session and its attendees, and the CSV export.
Split from sub_orientation.py by job; SubOrientationMixin
inherits this.
"""

import csv
import io

from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin


def session_status(session: Row) -> str:
    return "withdrawn" if session["withdrawn"] else "live"


def ack_status(attendee: Row) -> str:
    return "withdrawn" if attendee["withdrawn"] else "live"


def orientation_future_error(field: str, value: str, today: str) -> str | None:
    if value > today:
        return (
            f"{field} {value} is after today {today}; a session "
            "held or an acknowledgement given cannot be dated "
            "tomorrow — nothing was saved."
        )
    return None


class SubOrientationActionsMixin(ReasonErrorsMixin):
    # SubOrientationMixin provides these; declared for the checker.
    def _session(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _session_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _attendees(self, conn: Connection, session_pk: object) -> list[Row]:
        raise NotImplementedError

    def _session_refusal(self, session: Row, errors: list[str]) -> Response:
        return self.html(
            "Subcontractor orientation",
            self.errors_block(errors)
            + f"<p><a href='/subcontractor-orientation/{session['id']}'>"
            "Back to session</a></p>",
        )

    @staticmethod
    def _attendee_values(f: Fields) -> dict[str, str]:
        keys = (
            "attendee_id",
            "person_name",
            "trade",
            "acknowledgement",
            "ack_date",
            "ack_method",
        )
        return {k: f.get(k, "").strip() for k in keys}

    def _attendee_errors(self, session: Row, values: dict[str, str]) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("person_name", "trade")
            if not values[k]
        ]
        ack = values["acknowledgement"]
        if ack not in ("acknowledged", "not_acknowledged"):
            errors.append(
                "acknowledgement is not chosen; choose acknowledged "
                "or not_acknowledged — it is never chosen for you."
            )
        elif ack == "acknowledged":
            errors += [
                f"{k} is empty; an acknowledged attendee needs it — "
                "it is never filled in for you."
                for k in ("ack_date", "ack_method")
                if not values[k]
            ]
            if values["ack_date"] and not self.valid_date(values["ack_date"]):
                errors.append(
                    f"ack_date '{values['ack_date']}' is not a valid YYYY-MM-DD date."
                )
            elif values["ack_date"] and (
                problem := orientation_future_error(
                    "ack_date", values["ack_date"], self.today_fn().isoformat()
                )
            ):
                errors.append(problem)
            elif values["ack_date"] and values["ack_date"] < session["session_date"]:
                errors.append(
                    f"ack_date {values['ack_date']} is before the "
                    f"session date {session['session_date']}; an "
                    "acknowledgement cannot predate the session."
                )
        else:
            carried = [k for k in ("ack_date", "ack_method") if values[k]]
            if carried:
                errors.append(
                    "not_acknowledged attendee carries "
                    + " and ".join(carried)
                    + "; clear it, or record the acknowledgement "
                    "as acknowledged with its date and method."
                )
        return errors

    # -- session correct / withdraw / restore -----------------------------
    def _session_correct(self, conn: Connection, session: Row, f: Fields) -> Response:
        keys = ("company_name", "session_date", "presenter", "topics")
        values = {k: f.get(k, "").strip() for k in keys}
        errors = self._reason_errors(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if not values[k]
        ]
        if values["session_date"] and not self.valid_date(values["session_date"]):
            errors.append(
                f"session_date '{values['session_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif values["session_date"] and (
            problem := orientation_future_error(
                "session_date", values["session_date"], self.today_fn().isoformat()
            )
        ):
            errors.append(problem)
        elif values["session_date"]:
            early = conn.execute(
                "SELECT attendee_id, ack_date FROM "
                "sub_orientation_attendees WHERE session_id=? "
                "AND withdrawn=0 AND ack_date<>'' AND ack_date<?",
                (session["id"], values["session_date"]),
            ).fetchone()
            if early is not None:
                errors.append(
                    f"session_date {values['session_date']} would "
                    f"fall after {early['attendee_id']}'s "
                    f"acknowledgement on {early['ack_date']}; "
                    "correct that attendee first."
                )
        if errors:
            return self._session_refusal(session, errors)
        changes = [
            f"{k} {session[k]} -> {values[k]}"
            for k in keys
            if str(session[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE sub_orientation_sessions SET company_name=?, "
            "session_date=?, presenter=?, topics=?, "
            "correction_note=? WHERE id=?",
            (
                values["company_name"],
                values["session_date"],
                values["presenter"],
                values["topics"],
                self._note(session["correction_note"], note),
                session["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    def _session_withdraw(self, conn: Connection, session: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if session["withdrawn"]:
            errors.append(f"Session {session['session_id']} is already withdrawn.")
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_sessions SET withdrawn=1, "
            "withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                session["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    def _session_restore(self, conn: Connection, session: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not session["withdrawn"]:
            errors.append(f"Session {session['session_id']} is not withdrawn.")
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_sessions SET withdrawn=0, "
            "withdraw_reason='' WHERE id=?",
            (session["id"],),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    # -- attendee correct / withdraw / restore ----------------------------
    def sub_orientation_attendee_action(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        session_pk: str,
        attendee_pk: str,
    ) -> Response:
        session = self._session(conn, session_pk)
        if session is None:
            return self.html(
                "Subcontractor orientation", "<h1>Not found</h1>", "404 Not Found"
            )
        attendee = conn.execute(
            "SELECT * FROM sub_orientation_attendees WHERE id=? AND session_id=?",
            (attendee_pk, session_pk),
        ).fetchone()
        if attendee is None:
            return self.html(
                "Orientation attendee", "<h1>Not found</h1>", "404 Not Found"
            )
        if method != "POST":
            return self.redirect(f"/subcontractor-orientation/{session['id']}")
        form = f.get("form", "")
        if form == "restore":
            return self._attendee_restore(conn, session, attendee, f)
        if session["withdrawn"]:
            return self._session_refusal(
                session,
                [
                    (
                        f"Session {session['session_id']} is withdrawn "
                        f"({session['withdraw_reason']}); restore it "
                        "before changing its roster."
                    )
                ],
            )
        if attendee["withdrawn"]:
            return self._session_refusal(
                session,
                [
                    (
                        f"Attendee {attendee['attendee_id']} is "
                        f"withdrawn ({attendee['withdraw_reason']}); "
                        "restore it before correcting or withdrawing "
                        "it again."
                    )
                ],
            )
        if form == "correct":
            return self._attendee_correct(conn, session, attendee, f)
        if form == "withdraw":
            return self._attendee_withdraw(conn, session, attendee, f)
        return self._session_refusal(session, [f"Unknown form '{form}'."])

    def _attendee_correct(
        self, conn: Connection, session: Row, attendee: Row, f: Fields
    ) -> Response:
        values = self._attendee_values(f)
        values["attendee_id"] = attendee["attendee_id"]
        errors = self._reason_errors(f)
        errors += self._attendee_errors(session, values)
        if values["person_name"]:
            clash = conn.execute(
                "SELECT attendee_id FROM sub_orientation_attendees "
                "WHERE session_id=? AND lower(person_name)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (session["id"], values["person_name"], attendee["id"]),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{values['person_name']} is already on this "
                    f"roster as {clash['attendee_id']}; one person "
                    "is not listed twice on one session."
                )
        if errors:
            return self._session_refusal(session, errors)
        keys = ("person_name", "trade", "acknowledgement", "ack_date", "ack_method")
        changes = [
            f"{k} {attendee[k]} -> {values[k]}"
            for k in keys
            if str(attendee[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE sub_orientation_attendees SET person_name=?, "
            "trade=?, acknowledgement=?, ack_date=?, ack_method=?, "
            "correction_note=? WHERE id=?",
            (
                values["person_name"],
                values["trade"],
                values["acknowledgement"],
                values["ack_date"],
                values["ack_method"],
                self._note(attendee["correction_note"], note),
                attendee["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    def _attendee_withdraw(
        self, conn: Connection, session: Row, attendee: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_attendees SET withdrawn=1, "
            "withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                attendee["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    def _attendee_restore(
        self, conn: Connection, session: Row, attendee: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if not attendee["withdrawn"]:
            errors.append(f"Attendee {attendee['attendee_id']} is not withdrawn.")
        else:
            clash = conn.execute(
                "SELECT attendee_id FROM sub_orientation_attendees "
                "WHERE session_id=? AND lower(person_name)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (session["id"], attendee["person_name"], attendee["id"]),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{attendee['person_name']} is already on this "
                    f"roster as {clash['attendee_id']}; restoring "
                    "this attendee would list one person twice."
                )
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_attendees SET withdrawn=0, "
            "withdraw_reason='' WHERE id=?",
            (attendee["id"],),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    # -- export -----------------------------------------------------------
    def sub_orientation_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "session_id",
                "site",
                "company_name",
                "session_date",
                "presenter",
                "topics",
                "session_status",
                "attendee_id",
                "person_name",
                "trade",
                "acknowledgement",
                "ack_date",
                "ack_method",
                "attendee_status",
            ]
        )
        for session in reversed(self._session_rows(conn)):
            attendees = self._attendees(conn, session["id"])
            base = (
                session["session_id"],
                session["site_name"],
                session["company_name"],
                session["session_date"],
                session["presenter"],
                session["topics"],
                session_status(session),
            )
            if not attendees:
                writer.writerow([csv_cell(v) for v in (*base, "", "", "", "", "", "")])
            for a in attendees:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            *base,
                            a["attendee_id"],
                            a["person_name"],
                            a["trade"],
                            a["acknowledgement"],
                            a["ack_date"],
                            a["ack_method"],
                            ack_status(a),
                        )
                    ]
                )
        return self.download("subcontractor-orientation.csv", out.getvalue())
