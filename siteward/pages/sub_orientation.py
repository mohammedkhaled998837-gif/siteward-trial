"""Subcontractor orientation: session roster and acknowledgement.

29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in the recognition and avoidance of unsafe conditions
and in the regulations applicable to the work environment
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21).
That text names no orientation roster, no acknowledgement form
and no refresher interval, so the session, its topics and each
person's acknowledgement are entered by the manager as the
site's own record — nothing is assumed or preselected, and no
deadline is invented for a pending acknowledgement.  A person
who has not acknowledged is named as pending, never counted as
acknowledged.
"""

from typing import cast

from .boards_common import share
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    recorded_site,
)
from .sub_orientation_actions import (
    SubOrientationActionsMixin,
    ack_status,
    orientation_future_error,
    session_status,
)

ack_percent = share


class SubOrientationMixin(SubOrientationActionsMixin):
    def _session(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT s.*, st.name AS site_name "
                "FROM sub_orientation_sessions s "
                "JOIN sites st ON st.id=s.site_id WHERE s.id=?",
                (pk,),
            ).fetchone(),
        )

    def _session_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT s.*, st.name AS site_name "
                "FROM sub_orientation_sessions s "
                "JOIN sites st ON st.id=s.site_id ORDER BY s.id DESC"
            ).fetchall(),
        )

    def _attendees(self, conn: Connection, session_pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM sub_orientation_attendees "
                "WHERE session_id=? ORDER BY id",
                (session_pk,),
            ).fetchall(),
        )

    @staticmethod
    def _ack_counts(attendees: list[Row]) -> tuple[int, int, int]:
        live = [a for a in attendees if not a["withdrawn"]]
        acked = [a for a in live if a["acknowledgement"] == "acknowledged"]
        return len(live), len(acked), len(live) - len(acked)

    # -- list + create ----------------------------------------------------
    def sub_orientation(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._session_create(conn, f)
        sessions = self._session_rows(conn)
        live = [s for s in sessions if not s["withdrawn"]]
        pending = conn.execute(
            "SELECT COUNT(*) FROM sub_orientation_attendees a "
            "JOIN sub_orientation_sessions s ON s.id=a.session_id "
            "WHERE a.withdrawn=0 AND s.withdrawn=0 "
            "AND a.acknowledgement='not_acknowledged'"
        ).fetchone()[0]
        summary = (
            f"<div class='card'><b>Live sessions: {len(live)}</b> · "
            f"pending acknowledgements: {pending}</div>"
        )
        rows_html = ""
        for s in sessions:
            n_live, n_ack, n_not = self._ack_counts(self._attendees(conn, s["id"]))
            rows_html += (
                f"<tr><td><a href='/subcontractor-orientation/{s['id']}'>"
                f"{esc(s['session_id'])}</a></td>"
                f"<td>{esc(s['site_name'])}</td>"
                f"<td>{esc(s['company_name'])}</td>"
                f"<td>{esc(s['session_date'])}</td>"
                f"<td>{esc(s['presenter'])}</td>"
                f"<td>{n_live}</td><td>{n_ack}</td><td>{n_not}</td>"
                f"<td>{ack_percent(n_ack, n_live)}</td>"
                f"<td>{session_status(s)}</td></tr>"
            )
        body = (
            "<h1>Subcontractor orientation</h1>"
            "<p>One session per subcontractor crew: who was "
            "instructed, on what topics, and who has acknowledged "
            "it. Anyone not yet acknowledged is named as pending "
            "— no deadline is assumed.</p>"
            + summary
            + "<p><a href='/subcontractor-orientation.csv'>"
            "Export CSV</a></p>"
            "<form method='post' class='card'>"
            "<h2>New orientation session</h2>"
            "<label>Session ID</label><input name='session_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Subcontractor company</label>"
            "<input name='company_name'>"
            "<label>Session date (YYYY-MM-DD)</label>"
            "<input name='session_date'>"
            "<label>Presented by</label><input name='presenter'>"
            "<label>Topics covered</label><input name='topics'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Create session</button></form>"
            "<table><tr><th>Session</th><th>Site</th>"
            "<th>Company</th><th>Date</th><th>Presented by</th>"
            "<th>Live attendees</th><th>Acknowledged</th>"
            "<th>Not acknowledged</th><th>Acknowledged %</th>"
            "<th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Subcontractor orientation", body)

    def _session_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "session_id",
            "site_id",
            "company_name",
            "session_date",
            "presenter",
            "topics",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if k != "notes" and not values[k]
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
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if (
            site is not None
            and values["session_date"]
            and self.valid_date(values["session_date"])
        ):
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
        duplicate = duplicate_id_error(
            conn,
            "sub_orientation_sessions",
            "session_id",
            values["session_id"],
            "Session ID",
            "session",
        )
        if duplicate:
            errors.append(duplicate)
        if site is not None and values["session_date"]:
            other = self._identical_live_session(conn, site["id"], values)
            if other is not None and str(other["session_id"]).lower() != (
                values["session_id"].lower()
            ):
                errors.append(self._duplicate_session_error(other))
        if errors or site is None:
            return self.html(
                "Subcontractor orientation",
                self.errors_block(errors) + "<p><a href='/subcontractor-orientation'>"
                "Subcontractor orientation</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO sub_orientation_sessions(session_id, "
            "site_id, company_name, session_date, presenter, "
            "topics, notes) VALUES(?,?,?,?,?,?,?)",
            (
                values["session_id"],
                site["id"],
                values["company_name"],
                values["session_date"],
                values["presenter"],
                values["topics"],
                values["notes"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{cur.lastrowid}")

    # -- session screen + add attendee + session actions ------------------
    def sub_orientation_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        session = self._session(conn, pk)
        if session is None:
            return self.html(
                "Subcontractor orientation", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            form = f.get("form", "")
            if form == "add_attendee":
                return self._attendee_add(conn, session, f)
            if form == "correct":
                if session["withdrawn"]:
                    return self._session_refusal(
                        session,
                        [
                            (
                                f"Session {session['session_id']} is "
                                f"withdrawn ({session['withdraw_reason']}); "
                                "restore it before correcting it."
                            )
                        ],
                    )
                return self._session_correct(conn, session, f)
            if form == "withdraw":
                return self._session_withdraw(conn, session, f)
            if form == "restore":
                return self._session_restore(conn, session, f)
            return self._session_refusal(session, [f"Unknown form '{form}'."])
        attendees = self._attendees(conn, session["id"])
        n_live, n_ack, n_not = self._ack_counts(attendees)
        pending_names = [
            a["person_name"]
            for a in attendees
            if not a["withdrawn"] and a["acknowledgement"] == "not_acknowledged"
        ]
        pending_line = (
            "<br>Pending acknowledgement: " + esc(", ".join(pending_names))
            if pending_names
            else ""
        )
        rows_html = ""
        for a in attendees:
            action = f"/subcontractor-orientation/{session['id']}/attendee/{a['id']}"
            if a["withdrawn"]:
                forms = self._reason_form(action, "Restore attendee")
            elif session["withdrawn"]:
                forms = ""
            else:
                acked = a["acknowledgement"] == "acknowledged"
                forms = (
                    "<form method='post' "
                    f"action='{action}' class='card'>"
                    "<h2>Correct attendee</h2>"
                    "<input type='hidden' name='form' value='correct'>"
                    "<label>Person name</label>"
                    f"<input name='person_name' value='{esc(a['person_name'])}'>"
                    "<label>Trade / role</label>"
                    f"<input name='trade' value='{esc(a['trade'])}'>"
                    "<label>Acknowledgement</label>"
                    "<select name='acknowledgement'>"
                    "<option value=''>Choose…</option>"
                    "<option value='acknowledged'"
                    + (" selected" if acked else "")
                    + ">acknowledged</option>"
                    "<option value='not_acknowledged'"
                    + ("" if acked else " selected")
                    + ">not_acknowledged</option></select>"
                    "<label>Acknowledged on (YYYY-MM-DD)</label>"
                    f"<input name='ack_date' value='{esc(a['ack_date'])}'>"
                    "<label>How acknowledged</label>"
                    f"<input name='ack_method' value='{esc(a['ack_method'])}'>"
                    "<label>Reason</label><input name='reason'>"
                    "<label>Actor</label><input name='actor'>"
                    "<label>Date (YYYY-MM-DD)</label>"
                    "<input name='event_date'>"
                    "<button>Correct attendee</button></form>"
                    + self._reason_form(action, "Withdraw attendee")
                )
            rows_html += (
                f"<tr><td>{esc(a['attendee_id'])}</td>"
                f"<td>{esc(a['person_name'])}</td>"
                f"<td>{esc(a['trade'])}</td>"
                f"<td>{esc(a['acknowledgement'])}</td>"
                f"<td>{esc(a['ack_date'])}</td>"
                f"<td>{esc(a['ack_method'])}</td>"
                f"<td>{ack_status(a)}"
                + (f" ({esc(a['withdraw_reason'])})" if a["withdrawn"] else "")
                + "</td></tr>"
                + (
                    f"<tr><td colspan='7'>{esc(a['correction_note'])}</td></tr>"
                    if a["correction_note"]
                    else ""
                )
                + (f"<tr><td colspan='7'>{forms}</td></tr>" if forms else "")
            )
        body = (
            f"<h1>{esc(session['session_id'])} — "
            f"{esc(session['company_name'])} orientation</h1>"
            f"<div class='card'><b>Site:</b> {esc(session['site_name'])}<br>"
            f"<b>Session date:</b> {esc(session['session_date'])} · "
            f"presented by {esc(session['presenter'])}<br>"
            f"<b>Topics:</b> {esc(session['topics'])}<br>"
            f"<b>Live attendees: {n_live}</b> · acknowledged: {n_ack} · "
            f"not acknowledged: {n_not} · acknowledged "
            f"{ack_percent(n_ack, n_live)}{pending_line}<br>"
            f"Status: <b>{session_status(session)}</b>"
            + (f" ({esc(session['withdraw_reason'])})" if session["withdrawn"] else "")
            + "</div>"
            + (f"<p>{esc(session['notes'])}</p>" if session["notes"] else "")
            + (
                f"<p>{esc(session['correction_note'])}</p>"
                if session["correction_note"]
                else ""
            )
            + "<table><tr><th>Attendee</th><th>Name</th><th>Trade</th>"
            "<th>Acknowledgement</th><th>Acknowledged on</th>"
            "<th>How</th><th>Status</th></tr>" + rows_html + "</table>"
            "<p><a href='/subcontractor-orientation'>All sessions</a> · "
            "<a href='/subcontractor-orientation.csv'>Export CSV</a></p>"
        )
        if session["withdrawn"]:
            body += self._reason_form("", "Restore session")
        else:
            body += (
                "<form method='post' class='card'><h2>Add attendee</h2>"
                "<input type='hidden' name='form' value='add_attendee'>"
                "<label>Attendee ID</label><input name='attendee_id'>"
                "<label>Person name</label><input name='person_name'>"
                "<label>Trade / role</label><input name='trade'>"
                "<label>Acknowledgement</label>"
                "<select name='acknowledgement'>"
                "<option value=''>Choose…</option>"
                "<option value='acknowledged'>acknowledged</option>"
                "<option value='not_acknowledged'>"
                "not_acknowledged</option></select>"
                "<label>Acknowledged on (YYYY-MM-DD)</label>"
                "<input name='ack_date'>"
                "<label>How acknowledged</label><input name='ack_method'>"
                "<button>Add attendee</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct session</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Subcontractor company</label>"
                f"<input name='company_name' "
                f"value='{esc(session['company_name'])}'>"
                "<label>Session date (YYYY-MM-DD)</label>"
                f"<input name='session_date' "
                f"value='{esc(session['session_date'])}'>"
                "<label>Presented by</label>"
                f"<input name='presenter' value='{esc(session['presenter'])}'>"
                "<label>Topics covered</label>"
                f"<input name='topics' value='{esc(session['topics'])}'>"
                "<label>Notes</label>"
                f"<input name='notes' value='{esc(session['notes'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct session</button></form>"
                + self._reason_form("", "Withdraw session")
            )
        return self.html(f"{session['session_id']} — orientation", body)

    def _attendee_add(self, conn: Connection, session: Row, f: Fields) -> Response:
        values = self._attendee_values(f)
        errors: list[str] = []
        if session["withdrawn"]:
            errors.append(
                f"Session {session['session_id']} is withdrawn "
                f"({session['withdraw_reason']}); restore it before "
                "adding attendees."
            )
        errors += self._attendee_errors(conn, session, values)
        duplicate = duplicate_id_error(
            conn,
            "sub_orientation_attendees",
            "attendee_id",
            values["attendee_id"],
            "Attendee ID",
            "attendee",
        )
        if duplicate:
            errors.append(duplicate)
        if values["person_name"]:
            clash = self._live_attendee_clash(
                conn, session["id"], values["person_name"]
            )
            if clash is not None:
                errors.append(
                    f"{values['person_name']} is already on this "
                    f"roster as {clash['attendee_id']}; one person "
                    "is not listed twice on one session."
                )
        if errors:
            return self._session_refusal(session, errors)
        conn.execute(
            "INSERT INTO sub_orientation_attendees(attendee_id, "
            "session_id, person_name, trade, acknowledgement, "
            "ack_date, ack_method) VALUES(?,?,?,?,?,?,?)",
            (
                values["attendee_id"],
                session["id"],
                values["person_name"],
                values["trade"],
                values["acknowledgement"],
                values["ack_date"],
                values["ack_method"],
            ),
        )
        return self.redirect(f"/subcontractor-orientation/{session['id']}")
