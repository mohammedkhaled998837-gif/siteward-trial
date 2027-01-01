"""Attendee board: committee attendance per attendee at a date.

A view over the existing safety committee register, not a
second register. OSHA's worker-participation guidance names
establishing a safety committee as a way workers partner in
safety planning (README, Safety committee meetings); it sets
no attendance quota, so none is assumed and presence is read
exactly as chosen per attendee. The board is read at an as-of
date the manager enters and nothing is preselected. Per
attendee it shows meetings of live committees held by then
where they are listed, present and absent, the attendance
share in Decimal and undefined when none listed, the sites,
and the latest counted meeting with its age. Attendees of
withdrawn meetings and of meetings after the entered date
count apart and enter no listed count. Recording an attendee
or withdrawing or restoring a meeting on the committee
screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Attendee:
    def __init__(self, name: str) -> None:
        self.name = name
        self.listed = 0
        self.present = 0
        self.absent = 0
        self.sites: set[int] = set()
        self.latest = ""
        self.latest_date = ""
        self.latest_days = -1

    @property
    def attendance(self) -> str:
        return _share(self.present, self.listed)


class AttendeeBoardMixin(BoardCommonMixin):
    def _attendee_board_people(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Attendee], int, int]:
        people: dict[str, _Attendee] = {}
        withdrawn = 0
        after = 0
        for row in conn.execute(
            "SELECT a.name, a.present, m.meeting_id, m.meeting_date, "
            "m.site_id, m.withdrawn FROM committee_attendees a "
            "JOIN committee_meetings m ON m.id = a.meeting_id "
            "ORDER BY m.meeting_date, a.id"
        ):
            name = str(row["name"])
            entry = people.get(identity_key(name))
            if entry is None:
                entry = _Attendee(name)
                people[identity_key(name)] = entry
            if int(row["withdrawn"]):
                withdrawn += 1
                continue
            held = str(row["meeting_date"])
            if asof is not None and held > asof.isoformat():
                after += 1
                continue
            entry.listed += 1
            entry.sites.add(int(row["site_id"]))
            if int(row["present"]):
                entry.present += 1
            else:
                entry.absent += 1
            if held >= entry.latest_date:
                entry.latest_date = held
                entry.latest = str(row["meeting_id"])
                if asof is not None:
                    entry.latest_days = (asof - date.fromisoformat(held)).days
        return list(people.values()), withdrawn, after

    def _attendee_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Attendee board",
            href="/attendee-board",
        )

    def attendee_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._attendee_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people, withdrawn, after = self._attendee_board_people(conn, asof)
        listed = sum(entry.listed for entry in people)
        present = sum(entry.present for entry in people)
        absent = sum(entry.absent for entry in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Attendee board</h1>"
            "<p>Safety committee attendance per attendee, from the "
            "<a href='/committee'>committee meetings</a>: meetings "
            "of live committees held by the date you enter where "
            "each person is listed, present and absent as chosen "
            "per attendee. No attendance quota is assumed; the "
            "as-of date is yours to enter. Record an attendee or "
            "withdraw or restore a meeting on the committee "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(present, listed)
        summary = (
            f"<div class='card'><b>attendees: {len(people)}</b>"
            f" · listed: {listed}"
            f" · present: {present}"
            f" · absent: {absent}"
            f" · attendance: {share}"
            f" · withdrawn-meeting attendees: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read each attendee "
                "then; no date is assumed.</p>"
                + summary
                + form
                + self._attendee_board_table(people, None)
            )
            return self.html("Attendee board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/attendee-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._attendee_board_table(people, asof)
        )
        return self.html("Attendee board", body)

    def _attendee_board_table(self, people: list[_Attendee], asof: date | None) -> str:
        rows = ""
        for entry in people:
            if entry.listed == 0:
                state = "none by then"
            elif entry.absent == 0:
                state = "always present"
            elif entry.present == 0:
                state = "never present"
            else:
                state = "sometimes absent"
            counts = (
                f"{entry.listed} listed · {entry.present} present · "
                f"{entry.absent} absent · {len(entry.sites)} sites"
            )
            share = "undefined" if asof is None else entry.attendance
            latest = ""
            if entry.latest and asof is not None:
                latest = (
                    f"{esc(entry.latest)} on "
                    f"{esc(entry.latest_date)}, "
                    f"{entry.latest_days} days before"
                )
            rows += (
                f"<tr><td>{esc(entry.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Attendee</th><th>State</th>"
            "<th>Meetings</th><th>Attendance</th>"
            "<th>Latest counted meeting</th></tr>" + rows + "</table>"
        )

    def attendee_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._attendee_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people, _withdrawn, _after = self._attendee_board_people(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "attendee",
                "listed",
                "present",
                "absent",
                "attendance",
                "sites",
                "latest_meeting",
                "latest_meeting_date",
                "latest_meeting_days_before",
            ]
        )
        for entry in people:
            values: list[object] = [
                asof.isoformat(),
                entry.name,
                entry.listed,
                entry.present,
                entry.absent,
                entry.attendance,
                len(entry.sites),
                entry.latest,
                entry.latest_date,
                entry.latest_days if entry.latest else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("attendee-board.csv", out.getvalue())
