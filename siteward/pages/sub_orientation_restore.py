"""Subcontractor orientation actions: correct / withdraw /
restore the session and its attendees, and the CSV export.
Split from sub_orientation.py by job; SubOrientationMixin
inherits this.
"""

import csv
import io
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, cast

from .. import importing
from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

identity_key = cast(Callable[[object], str], importing.identity_key)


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


class SubOrientationRestoreMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _identical_live_session(
            conn: Connection,
            site_id: object,
            values: Mapping[str, str],
            exclude_id: object = None,
        ) -> Row | None: ...

        @staticmethod
        def _duplicate_session_error(other: Row) -> str: ...

        @staticmethod
        def _ended_company_session_error(
            conn: Connection,
            company_name: str,
            session_date: str,
            what: str = "orientation session",
        ) -> str | None: ...

        @staticmethod
        def _live_attendee_clash(
            conn: Connection,
            session_id: object,
            person_name: str,
            exclude_id: object = None,
        ) -> Row | None: ...

        def _session_refusal(self, session: Row, errors: list[str]) -> Response: ...

        @staticmethod
        def _attendee_values(f: Fields) -> dict[str, str]: ...

        def _attendee_errors(
            self, conn: Connection, session: Row, values: dict[str, str]
        ) -> list[str]: ...

        @staticmethod
        def _event_text(f: Fields) -> str: ...

    def _session(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _session_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _attendees(self, conn: Connection, session_pk: object) -> list[Row]:
        raise NotImplementedError

    def _session_restore(self, conn: Connection, session: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not session["withdrawn"]:
            errors.append(f"Session {session['session_id']} is not withdrawn.")
        else:
            other = self._identical_live_session(
                conn,
                session["site_id"],
                {
                    k: str(session[k] or "")
                    for k in (
                        "company_name",
                        "session_date",
                        "presenter",
                        "topics",
                        "notes",
                    )
                },
                exclude_id=session["id"],
            )
            if other is not None:
                errors.append(self._duplicate_session_error(other))
            # Restoring brings the session back live at its site,
            # so the same site-life rule as creating it applies:
            # a session dated after the site closed (withdrawn
            # before closure, so closure was not blocked) stays
            # withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (session["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(session["session_date"]), "orientation session"
            )
            if problem:
                errors.append(problem)
            ended_problem = self._ended_company_session_error(
                conn, str(session["company_name"]), str(session["session_date"])
            )
            if ended_problem:
                errors.append(ended_problem)
            # Restoring the session also revives its standing
            # attendees, so each acknowledgement binds to the
            # site's life like recording or restoring that
            # attendee does: one dated after the site closed
            # (the session withdrawn before closure, so closure
            # was not blocked) stays out with the session. A
            # withdrawn attendee binds nothing.
            for attendee in conn.execute(
                "SELECT ack_date FROM sub_orientation_attendees "
                "WHERE session_id=? AND withdrawn=0 AND ack_date<>'' "
                "ORDER BY ack_date",
                (session["id"],),
            ):
                ack_problem = self.lifecycle_error(
                    site,
                    str(attendee["ack_date"]),
                    "orientation acknowledgement",
                ) or self._ended_company_session_error(
                    conn,
                    str(session["company_name"]),
                    str(attendee["ack_date"]),
                    "orientation acknowledgement",
                )
                if ack_problem:
                    errors.append(ack_problem)
                    break
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_sessions SET withdrawn=0, "
            "withdraw_reason='', correction_note=? WHERE id=?",
            (
                self._note(
                    session["correction_note"],
                    f"restored: {self._event_text(f)}",
                ),
                session["id"],
            ),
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
        # A withdrawn session refuses roster changes until it is
        # restored, restoring an attendee included: a live attendee
        # must not stand on a withdrawn session and revive with it
        # without anyone restoring them on a live session.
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
        if form == "restore":
            return self._attendee_restore(conn, session, attendee, f)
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
        errors += self._attendee_errors(conn, session, values)
        if values["person_name"]:
            clash = self._live_attendee_clash(
                conn, session["id"], values["person_name"], attendee["id"]
            )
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
        if not changes:
            return self._session_refusal(
                session,
                [
                    (
                        f"Attendee {attendee['attendee_id']} already "
                        "stands with these values; nothing changed, so "
                        "no correction was recorded."
                    )
                ],
            )
        note = "; ".join(changes) + (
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
            "withdraw_reason=?, correction_note=? WHERE id=?",
            (
                self._event_text(f),
                self._note(
                    attendee["correction_note"],
                    f"withdrawn: {self._event_text(f)}",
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
            clash = self._live_attendee_clash(
                conn, session["id"], attendee["person_name"], attendee["id"]
            )
            if clash is not None:
                errors.append(
                    f"{attendee['person_name']} is already on this "
                    f"roster as {clash['attendee_id']}; restoring "
                    "this attendee would list one person twice."
                )
            # The session date may have been corrected later while
            # this attendee was withdrawn (that check reads the
            # standing roster only); restoring would revive an
            # acknowledgement dated before the session it
            # acknowledges, which add/correct refuse by name.
            if attendee["ack_date"] and attendee["ack_date"] < session["session_date"]:
                errors.append(
                    f"Attendee {attendee['attendee_id']} acknowledged "
                    f"on {attendee['ack_date']}, before the session "
                    f"date {session['session_date']}; an "
                    "acknowledgement cannot predate the session, so "
                    "the attendee stays withdrawn. Correct the "
                    "session date first if it is wrong."
                )
            if attendee["ack_date"]:
                # The site may have closed before the
                # acknowledgement date while this attendee stood
                # withdrawn, so closure was not blocked; restoring
                # would strand it after closure, the state add
                # and correct refuse by name.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (session["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site,
                    str(attendee["ack_date"]),
                    "orientation acknowledgement",
                )
                if problem:
                    errors.append(problem)
                ended_problem = self._ended_company_session_error(
                    conn,
                    str(session["company_name"]),
                    str(attendee["ack_date"]),
                    "orientation acknowledgement",
                )
                if ended_problem:
                    errors.append(ended_problem)
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_attendees SET withdrawn=0, "
            "withdraw_reason='', correction_note=? WHERE id=?",
            (
                self._note(
                    attendee["correction_note"],
                    f"restored: {self._event_text(f)}",
                ),
                attendee["id"],
            ),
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
                "notes",
                "session_status",
                "session_correction_note",
                "session_withdraw_reason",
                "attendee_id",
                "person_name",
                "trade",
                "acknowledgement",
                "ack_date",
                "ack_method",
                "attendee_status",
                "session_correction_note",
                "attendee_correction_note",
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
                session["notes"],
                session_status(session),
                session["correction_note"],
                session["withdraw_reason"],
            )
            if not attendees:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            *base,
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            session["correction_note"],
                            "",
                        )
                    ]
                )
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
                            session["correction_note"],
                            a["correction_note"],
                        )
                    ]
                )
        return self.download("subcontractor-orientation.csv", out.getvalue())
