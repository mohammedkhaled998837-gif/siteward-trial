"""Safety committee meeting pages: attendees, decisions linked to
corrective actions, overdue decisions, withdraw/restore, export.

OSHA's worker-participation guidance names establishing a safety
committee as a way workers partner in safety planning
(https://www.osha.gov/sites/default/files/SHP_Worker_Participation.pdf).
No federal rule sets this committee's cadence, so the manager
enters it in days for each meeting; nothing is preselected, and
the next meeting due date is meeting date + that cadence.  A
decision converts into exactly one corrective action, linked
both ways, so the decision and the work are each counted once.
"""

from datetime import date, timedelta

from .committee_common import (
    _csv_cell,
    _empty_field_errors,
    _identical_live_meeting,
    _identical_meeting_error,
    _next_due,
)
from .committee_csv import CommitteeCsvMixin
from .committee_detail import CommitteeDetailMixin
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    interval_days_value,
    recorded_site,
)

__all__ = ["CommitteeMixin", "_csv_cell", "_next_due"]


class CommitteeMixin(CommitteeDetailMixin, CommitteeCsvMixin):
    # -- list + create --------------------------------------------------
    def committee(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._committee_create(conn, f)
        today = self.today_fn().isoformat()
        meetings, decisions, overdue = self._counts(conn, today)
        rows = conn.execute(
            "SELECT m.*, s.name AS site_name FROM committee_meetings m "
            "JOIN sites s ON s.id=m.site_id "
            "ORDER BY m.meeting_date DESC, m.id DESC"
        ).fetchall()
        rows_html = ""
        for m in rows:
            present, absent = conn.execute(
                "SELECT SUM(present), SUM(1-present) FROM committee_attendees "
                "WHERE meeting_id=?",
                (m["id"],),
            ).fetchone()
            decs = self._decision_rows(conn, m["id"])
            late = sum(1 for d in decs if self._overdue(d, today))
            next_due = _next_due(m)
            later = conn.execute(
                "SELECT COUNT(*) FROM committee_meetings WHERE site_id=? "
                "AND withdrawn=0 AND meeting_date>?",
                (m["site_id"], m["meeting_date"]),
            ).fetchone()[0]
            meeting_late = not m["withdrawn"] and next_due < today and not later
            status = "withdrawn" if m["withdrawn"] else "held"
            rows_html += (
                f"<tr><td><a href='/committee/{m['id']}'>"
                f"{esc(m['meeting_id'])}</a></td>"
                f"<td>{esc(m['site_name'])}</td><td>{esc(m['meeting_date'])}</td>"
                f"<td>{esc(m['chair'])}</td><td>{status}</td>"
                f"<td>present {int(present or 0)} · absent {int(absent or 0)}</td>"
                f"<td>{len(decs)} (overdue {late})</td>"
                f"<td>{next_due}"
                + (" <b class='overdue'>overdue meeting</b>" if meeting_late else "")
                + "</td></tr>"
            )
        body = (
            "<h1>Safety committee meetings</h1>"
            "<p>Who was there, what was decided, and which decisions "
            "became corrective actions. The cadence is yours to enter "
            "in days; no period is preselected.</p>"
            f"<div class='card'><b>Live meetings:</b> {meetings} · "
            f"decisions: {decisions} · overdue decisions: {overdue} "
            f"(as of {today})</div>"
            "<p><a href='/committee.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>New meeting</h2>"
            "<label>Meeting ID</label><input name='meeting_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Meeting date (YYYY-MM-DD)</label>"
            "<input name='meeting_date'>"
            "<label>Chair</label><input name='chair'>"
            "<label>Cadence in days — you enter it</label>"
            "<input name='cadence_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record meeting</button></form>"
            "<table><tr><th>Meeting</th><th>Site</th><th>Date</th>"
            "<th>Chair</th><th>Status</th><th>Attendees</th>"
            "<th>Decisions</th><th>Next due</th></tr>" + rows_html + "</table>"
        )
        return self.html("Safety committee meetings", body)

    def _committee_create(self, conn: Connection, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "meeting_id",
                "site_id",
                "meeting_date",
                "chair",
                "cadence_days",
                "notes",
            )
        }
        errors = _empty_field_errors(
            (k, values[k]) for k in ("meeting_id", "site_id", "meeting_date", "chair")
        )
        cadence = values["cadence_days"]
        # Decimal digits in any script count and leading zeros are
        # padding, not size; a superscript is a digit int() cannot
        # read, and an Arabic-Indic zero is still zero.
        if not cadence.isdecimal() or interval_days_value(cadence) < 1:
            errors.append(
                f"cadence_days '{cadence}' is not a whole number of "
                "days of at least 1; enter the cadence your committee "
                "uses — none is preselected."
            )
        elif self.valid_date(values["meeting_date"]):
            # The next due date must be a date the program can
            # show; a cadence that runs past the calendar is
            # refused by name instead of breaking the list.
            try:
                if interval_days_value(cadence) > 9_999_999:
                    raise OverflowError
                date.fromisoformat(values["meeting_date"]) + timedelta(
                    days=interval_days_value(cadence)
                )
            except OverflowError:
                errors.append(
                    f"cadence_days '{cadence}' puts the next meeting "
                    "due past any date that can be shown; enter the "
                    "cadence your committee uses."
                )
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if values["meeting_date"] and not self.valid_date(values["meeting_date"]):
            errors.append(
                f"meeting_date '{values['meeting_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif values["meeting_date"] > self.today_fn().isoformat():
            # A meeting records who was there and what was decided:
            # dated after today (one day late is the usual typo) it
            # reads held and pushes the next due date out before
            # anyone has met.
            errors.append(
                f"meeting_date {values['meeting_date']} is after today "
                f"{self.today_fn().isoformat()}; a meeting is recorded "
                "after it is held, so enter the date it was held."
            )
        if site is not None and self.valid_date(values["meeting_date"]):
            problem = self.lifecycle_error(site, values["meeting_date"], "meeting")
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "committee_meetings",
            "meeting_id",
            values["meeting_id"],
            "Meeting ID",
            "meeting",
        )
        if duplicate:
            errors.append(duplicate)
        if (
            site is not None
            and self.valid_date(values["meeting_date"])
            and cadence.isdecimal()
            and interval_days_value(cadence) >= 1
        ):
            # The identical live meeting resubmitted under a new
            # id is the same meeting entered twice: it would
            # double the live-meeting count. A withdrawn meeting
            # does not block re-recording.
            other = _identical_live_meeting(
                conn,
                site["id"],
                values["meeting_date"],
                values["chair"],
                interval_days_value(cadence),
                values["notes"],
                exclude_meeting_id=values["meeting_id"],
            )
            if other is not None:
                errors.append(_identical_meeting_error(other))
        if errors or site is None:
            return self.html(
                "Safety committee meetings",
                self.errors_block(errors)
                + "<p><a href='/committee'>Safety committee meetings</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO committee_meetings(meeting_id, site_id, "
            "meeting_date, chair, cadence_days, notes) VALUES(?,?,?,?,?,?)",
            (
                values["meeting_id"],
                site["id"],
                values["meeting_date"],
                values["chair"],
                interval_days_value(cadence),
                values["notes"],
            ),
        )
        return self.redirect(f"/committee/{cur.lastrowid}")
