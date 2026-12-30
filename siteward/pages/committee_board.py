"""Committee board: latest live meeting per site at an entered date.

A view over the safety committee register, not a second register.
OSHA's worker-participation guidance names establishing a safety
committee as a way workers partner in safety planning
(https://www.osha.gov/sites/default/files/SHP_Worker_Participation.pdf).
No federal rule sets this committee's cadence, so the cadence stays
the one the manager entered for each meeting and the board is read
at a date the manager enters; nothing is assumed or preselected.
Per site the board names the latest live meeting, its next due
date (meeting date plus entered cadence), whether that date is
overdue, due today, or in date at the entered date, the attendance
share of that meeting in Decimal (undefined when the meeting has
no attendees recorded or the site has no live meeting), and the
decisions still open and overdue. A decision is open while its
corrective action was not closed by the entered date, or while it
was never converted; it is overdue when open past its due date.
Sites with no live
meeting are named, never hidden; withdrawn meetings are counted
apart and enter no state, and meetings after the entered date
enter no count. Recording, withdrawing, or restoring a meeting,
or adding attendees or decisions, on the committee screens moves
the board.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .committee import _csv_cell, _next_due
from .common import Connection, Fields, Files, Response, Row, esc


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.latest: Row | None = None
        self.live = 0
        self.withdrawn = 0
        self.present = 0
        self.absent = 0
        self.decisions = 0
        self.open_decisions = 0
        self.overdue_decisions = 0

    def state(self, asof: date) -> str:
        if self.latest is None:
            return "no live meeting"
        due = date.fromisoformat(_next_due(self.latest))
        if due < asof:
            return "overdue"
        if due == asof:
            return "due today"
        return "in date"

    def days(self, asof: date) -> int:
        if self.latest is None:
            return 0
        due = date.fromisoformat(_next_due(self.latest))
        return abs((asof - due).days)


class CommitteeBoardMixin(BoardCommonMixin):
    def _committee_board_sites(
        self, conn: Connection, asof: date | None
    ) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        meetings = conn.execute(
            "SELECT * FROM committee_meetings ORDER BY meeting_date, id"
        ).fetchall()
        for meeting in meetings:
            if asof is not None and meeting["meeting_date"] > asof.isoformat():
                continue
            site = sites.get(int(meeting["site_id"]))
            if site is None:
                continue
            if meeting["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            site.latest = cast(Row, meeting)
        for site in sites.values():
            if site.latest is None:
                continue
            present, absent = conn.execute(
                "SELECT SUM(present), SUM(1-present) FROM committee_attendees "
                "WHERE meeting_id=?",
                (site.latest["id"],),
            ).fetchone()
            site.present = int(present or 0)
            site.absent = int(absent or 0)
        decisions = conn.execute(
            "SELECT d.due_date, m.site_id, a.status AS action_status, "
            "a.closed_date "
            "FROM committee_decisions d "
            "JOIN committee_meetings m ON m.id=d.meeting_id "
            "LEFT JOIN actions a ON a.id=d.action_id "
            "WHERE m.withdrawn=0"
            + (" AND m.meeting_date<=?" if asof is not None else ""),
            (asof.isoformat(),) if asof is not None else (),
        ).fetchall()
        for decision in decisions:
            site = sites.get(int(decision["site_id"]))
            if site is None:
                continue
            site.decisions += 1
            closed_date = str(decision["closed_date"] or "")
            if decision["action_status"] == "closed" and (
                asof is None or not closed_date or closed_date <= asof.isoformat()
            ):
                continue
            site.open_decisions += 1
            if asof is not None and decision["due_date"] < asof.isoformat():
                site.overdue_decisions += 1
        return sorted(sites.values(), key=lambda s: s.name)

    def _committee_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Committee board",
            href="/committee-board",
        )

    def committee_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._committee_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._committee_board_sites(conn, asof)
        with_live = sum(1 for s in sites if s.latest is not None)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        decisions = sum(s.decisions for s in sites)
        open_decisions = sum(s.open_decisions for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Committee board</h1>"
            "<p>The latest live safety committee meeting per site, "
            "from the <a href='/committee'>safety committee "
            "register</a>: next due is the meeting date plus the "
            "cadence in days entered for that meeting, and the "
            "attendance share is present over recorded attendees "
            "at that meeting. No committee cadence is assumed; "
            "record, withdraw, or restore a meeting, or add "
            "attendees or decisions, on the committee screens and "
            "the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which sites "
                "are overdue, due today, or in date then; no date is "
                "assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · with live meeting: {with_live}"
                f" · no live meeting: {len(sites) - with_live}"
                f" · live meetings: {live}"
                f" · withdrawn: {withdrawn}"
                f" · decisions: {decisions}"
                f" · open decisions: {open_decisions}</div>"
                + form
                + self._committee_board_table(sites, None)
            )
            return self.html("Committee board", body)
        overdue = sum(1 for s in sites if s.state(asof) == "overdue")
        due_today = sum(1 for s in sites if s.state(asof) == "due today")
        in_date = sum(1 for s in sites if s.state(asof) == "in date")
        overdue_decisions = sum(s.overdue_decisions for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live meeting: {with_live}"
            f" · no live meeting: {len(sites) - with_live}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · live meetings: {live}"
            f" · withdrawn: {withdrawn}"
            f" · decisions: {decisions}"
            f" · open decisions: {open_decisions}"
            f" · overdue decisions: {overdue_decisions}</div>"
            + form
            + f"<p><a href='/committee-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._committee_board_table(sites, asof)
        )
        return self.html("Committee board", body)

    def _committee_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            meeting = site.latest
            if meeting is None:
                rows += (
                    f"<tr><td>{esc(site.name)}</td>"
                    "<td>no live meeting</td><td></td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{site.live} live · {site.withdrawn} withdrawn</td>"
                    f"<td>{site.decisions} decisions · "
                    f"{site.open_decisions} open "
                    f"(overdue {site.overdue_decisions})</td></tr>"
                )
                continue
            state = site.state(asof) if asof is not None else "latest live"
            if asof is not None and state == "overdue":
                state = f"overdue {site.days(asof)} days"
            elif asof is not None and state == "in date":
                state = f"in date, {site.days(asof)} days left"
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td><a href='/committee/{meeting['id']}'>"
                f"{esc(meeting['meeting_id'])}</a> "
                f"{esc(meeting['meeting_date'])}, chair "
                f"{esc(meeting['chair'])}, present {site.present} · "
                f"absent {site.absent}</td>"
                f"<td>{_next_due(meeting)}</td>"
                "<td>" + _share(site.present, site.present + site.absent) + "</td>"
                f"<td>{site.live} live · {site.withdrawn} withdrawn</td>"
                f"<td>{site.decisions} decisions · "
                f"{site.open_decisions} open "
                f"(overdue {site.overdue_decisions})</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Latest live meeting</th><th>Next due</th>"
            "<th>Attendance share</th><th>Meetings</th>"
            "<th>Decisions</th></tr>" + rows + "</table>"
        )

    def committee_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._committee_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._committee_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "state",
                "days",
                "latest_meeting_id",
                "latest_meeting_date",
                "chair",
                "present",
                "absent",
                "attendance_share",
                "next_due",
                "live_meetings",
                "withdrawn_meetings",
                "decisions",
                "open_decisions",
                "overdue_decisions",
            ]
        )
        for site in sites:
            meeting = site.latest
            if meeting is None:
                values: list[object] = [
                    asof.isoformat(),
                    site.name,
                    "no live meeting",
                    0,
                    "",
                    "",
                    "",
                    "",
                    "",
                    "undefined",
                    "",
                    site.live,
                    site.withdrawn,
                    site.decisions,
                    site.open_decisions,
                    site.overdue_decisions,
                ]
            else:
                values = [
                    asof.isoformat(),
                    site.name,
                    site.state(asof),
                    site.days(asof),
                    meeting["meeting_id"],
                    meeting["meeting_date"],
                    meeting["chair"],
                    site.present,
                    site.absent,
                    _share(site.present, site.present + site.absent),
                    _next_due(meeting),
                    site.live,
                    site.withdrawn,
                    site.decisions,
                    site.open_decisions,
                    site.overdue_decisions,
                ]
            writer.writerow([_csv_cell(v) for v in values])
        return self.download("committee-board.csv", out.getvalue())
