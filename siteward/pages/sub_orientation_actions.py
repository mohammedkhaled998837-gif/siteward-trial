"""Subcontractor orientation actions: correct / withdraw /
restore the session and its attendees, and the CSV export.
Split from sub_orientation.py by job; SubOrientationMixin
inherits this.
"""

from collections.abc import Callable, Mapping
from typing import cast

from .. import importing
from .common import Connection, Fields, Response, Row
from .sub_orientation_restore import SubOrientationRestoreMixin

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


class SubOrientationActionsMixin(SubOrientationRestoreMixin):
    # SubOrientationMixin provides these; declared for the checker.
    def _session(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _session_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _attendees(self, conn: Connection, session_pk: object) -> list[Row]:
        raise NotImplementedError

    @staticmethod
    def _identical_live_session(
        conn: Connection,
        site_id: object,
        values: Mapping[str, str],
        exclude_id: object = None,
    ) -> Row | None:
        # The identical live session under another id is the same
        # session entered twice and would double the live count,
        # however it arrives: create, correct or restore. A
        # withdrawn session does not block.
        text_fields = ("company_name", "presenter", "topics", "notes")
        for other in conn.execute(
            "SELECT * FROM sub_orientation_sessions "
            "WHERE site_id=? AND session_date=? "
            "AND withdrawn=0 ORDER BY id",
            (site_id, values["session_date"]),
        ):
            if other["id"] == exclude_id:
                continue
            if all(
                identity_key(str(other[k] or "")) == identity_key(values[k])
                for k in text_fields
            ):
                return cast(Row, other)
        return None

    @staticmethod
    def _duplicate_session_error(other: Row) -> str:
        return (
            f"This session is already recorded as "
            f"{other['session_id']} with the same site, "
            f"company, session date, presenter, topics "
            f"and notes; the same session is never "
            f"recorded twice. Nothing was saved."
        )

    @staticmethod
    def _ended_company_session_error(
        conn: Connection,
        company_name: str,
        session_date: str,
        what: str = "orientation session",
    ) -> str | None:
        # The session names its subcontractor in text; when that
        # company is recorded and its engagement ended before the
        # session date, the crew was oriented after its company
        # left, like a permit naming an ended company. Create,
        # correct and restore all refuse it; an unregistered name
        # is free text with no engagement to check against, and a
        # session on the end date itself stands. An attendee's
        # acknowledgement is given by that same crew, so the same
        # door refuses an acknowledgement dated after the end at
        # add, correct and restore (the attendee or the session).
        company = next(
            (
                row
                for row in conn.execute("SELECT * FROM companies ORDER BY id")
                if identity_key(str(row["name"])) == identity_key(company_name)
            ),
            None,
        )
        if (
            company is not None
            and company["ended_date"]
            and session_date > str(company["ended_date"])
        ):
            return (
                f"{what} date {session_date} is after "
                f"'{company['name']}' ended its engagement "
                f"{company['ended_date']}; a subcontractor crew is "
                "not oriented after its company has left — reopen "
                "the engagement, or correct the company or the "
                f"{what.removeprefix('orientation ')} date. "
                "Nothing was saved."
            )
        return None

    @staticmethod
    def _live_attendee_clash(
        conn: Connection,
        session_id: object,
        person_name: str,
        exclude_id: object = None,
    ) -> Row | None:
        # One person is not listed twice on one roster, however
        # the name is respelled: add, correct and restore all
        # compare by identity, and a withdrawn attendee does
        # not block re-recording.
        for other in conn.execute(
            "SELECT * FROM sub_orientation_attendees "
            "WHERE session_id=? AND withdrawn=0 ORDER BY id",
            (session_id,),
        ):
            if other["id"] == exclude_id:
                continue
            if identity_key(str(other["person_name"] or "")) == identity_key(
                person_name
            ):
                return cast(Row, other)
        return None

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

    def _attendee_errors(
        self, conn: Connection, session: Row, values: dict[str, str]
    ) -> list[str]:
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
            if values["ack_date"] and self.valid_date(values["ack_date"]):
                # The acknowledgement is given at the session's
                # site too, so it cannot be dated after that site
                # closed, as the session itself cannot; add and
                # correct share this door.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (session["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, values["ack_date"], "orientation acknowledgement"
                )
                if problem:
                    errors.append(problem)
                ended_problem = self._ended_company_session_error(
                    conn,
                    str(session["company_name"]),
                    values["ack_date"],
                    "orientation acknowledgement",
                )
                if ended_problem:
                    errors.append(ended_problem)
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
        # Notes are optional at creation, so a submitted blank
        # clears them with the reason; an old form without the
        # field keeps the recorded notes.
        values["notes"] = (
            f.get("notes", "").strip() if "notes" in f else str(session["notes"])
        )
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
        if values["session_date"] and self.valid_date(values["session_date"]):
            # Same site-life rule as creating the session: a
            # correction cannot move it before the site opened
            # or after it closed.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (session["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["session_date"], "orientation session"
            )
            if problem:
                errors.append(problem)
            ended_problem = self._ended_company_session_error(
                conn, values["company_name"], values["session_date"]
            )
            if ended_problem:
                errors.append(ended_problem)
            if not session["withdrawn"]:
                # Correcting the company name re-homes the standing
                # roster too: an acknowledgement dated after the
                # new company's engagement ended would strand it
                # the same way adding it there would.
                for attendee in conn.execute(
                    "SELECT ack_date FROM sub_orientation_attendees "
                    "WHERE session_id=? AND withdrawn=0 AND ack_date<>'' "
                    "ORDER BY ack_date",
                    (session["id"],),
                ):
                    ack_problem = self._ended_company_session_error(
                        conn,
                        values["company_name"],
                        str(attendee["ack_date"]),
                        "orientation acknowledgement",
                    )
                    if ack_problem:
                        errors.append(ack_problem)
                        break
        if not session["withdrawn"] and values["session_date"]:
            other = self._identical_live_session(
                conn, session["site_id"], values, exclude_id=session["id"]
            )
            if other is not None:
                errors.append(self._duplicate_session_error(other))
        if errors:
            return self._session_refusal(session, errors)
        changes = [
            f"{k} {session[k]} -> {values[k]}"
            for k in (*keys, "notes")
            if str(session[k]) != values[k]
        ]
        if not changes:
            return self._session_refusal(
                session,
                [
                    (
                        f"Session {session['session_id']} already stands "
                        "with these values; nothing changed, so no "
                        "correction was recorded."
                    )
                ],
            )
        note = "; ".join(changes) + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE sub_orientation_sessions SET company_name=?, "
            "session_date=?, presenter=?, topics=?, notes=?, "
            "correction_note=? WHERE id=?",
            (
                values["company_name"],
                values["session_date"],
                values["presenter"],
                values["topics"],
                values["notes"],
                self._note(session["correction_note"], note),
                session["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")

    @staticmethod
    def _event_text(f: Fields) -> str:
        return (
            f"{f['reason'].strip()} ({f['actor'].strip()}, {f['event_date'].strip()})"
        )

    def _session_withdraw(self, conn: Connection, session: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if session["withdrawn"]:
            errors.append(f"Session {session['session_id']} is already withdrawn.")
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "UPDATE sub_orientation_sessions SET withdrawn=1, "
            "withdraw_reason=?, correction_note=? WHERE id=?",
            (
                self._event_text(f),
                self._note(
                    session["correction_note"],
                    f"withdrawn: {self._event_text(f)}",
                ),
                session["id"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")
