"""Attendance board: toolbox attendance per worker at a date.

A view over the existing toolbox talk register, not a second
register. The instruction duty behind the record is
1926.21(b)(2) (README, Toolbox talks); it prescribes no
frequency or attendance quota, so none is assumed, and the
expected roster stays frozen as recorded on each talk. The
board is read at an as-of date the manager enters and nothing
is preselected. Per worker it shows live talks they were
expected at by then, present and absent with the share in
Decimal and undefined when they were expected at none, the
sites covered, and the latest live expected talk with its
topic, whether they were present, and days before the date.
Withdrawn talks and talks dated after the entered date are
counted apart and enter no live count; a worker expected at
no live talk by then is named. Recording, correcting,
withdrawing, or restoring a talk on the toolbox screens moves
the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Worker:
    def __init__(self, employee_id: str, name: str) -> None:
        self.employee_id = employee_id
        self.name = name
        self.expected = 0
        self.present = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.latest_date = ""
        self.latest_topic = ""
        self.latest_present = False

    @property
    def absent(self) -> int:
        return self.expected - self.present

    @property
    def share(self) -> str:
        return _share(self.present, self.expected)


class AttendanceBoardMixin(BoardCommonMixin):
    def _attendance_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Worker]:
        people: dict[str, _Worker] = {}
        for row in conn.execute(
            "SELECT a.employee_id, a.full_name, a.present, "
            "t.talk_date, t.topic, t.withdrawn, s.name AS site_name "
            "FROM toolbox_attendance a "
            "JOIN toolbox_talks t ON t.id=a.talk_id "
            "JOIN sites s ON s.id=t.site_id "
            "ORDER BY t.talk_date, t.id, a.id"
        ):
            key = str(row["employee_id"])
            person = people.get(key)
            if person is None:
                person = _Worker(key, str(row["full_name"]))
                people[key] = person
            person.name = str(row["full_name"])
            if asof is not None and str(row["talk_date"]) > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.expected += 1
            person.present += int(row["present"])
            person.sites.add(str(row["site_name"]))
            person.latest_date = str(row["talk_date"])
            person.latest_topic = str(row["topic"])
            person.latest_present = bool(row["present"])
        return list(people.values())

    def _attendance_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Attendance board",
            href="/attendance-board",
        )

    def attendance_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._attendance_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._attendance_board_rows(conn, asof)
        expected = sum(p.expected for p in people)
        present = sum(p.present for p in people)
        absent = sum(p.absent for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Attendance board</h1>"
            "<p>Toolbox talk attendance per worker, from the "
            "<a href='/toolbox'>toolbox register</a>: live talks "
            "each worker was expected at by the date you enter, "
            "present and absent as recorded, sites covered, and "
            "the latest live expected talk. No talk frequency or "
            "attendance quota is built in; the as-of date is "
            "yours to enter. Record, correct, withdraw, or "
            "restore a talk on the toolbox screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(present, expected)
        summary = (
            f"<div class='card'><b>workers: {len(people)}</b>"
            f" · expected: {expected}"
            f" · present: {present}"
            f" · absent: {absent}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · attendance share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read attendance "
                "by then; no date is assumed.</p>"
                + summary
                + form
                + self._attendance_board_table(people, None)
            )
            return self.html("Attendance board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/attendance-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._attendance_board_table(people, asof)
        )
        return self.html("Attendance board", body)

    def _attendance_board_table(self, people: list[_Worker], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.expected} expected · {person.present} present · "
                f"{person.absent} absent · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_date and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                state = "present" if person.latest_present else "absent"
                latest = (
                    f"{esc(person.latest_topic)} on "
                    f"{esc(person.latest_date)}, {state}, {days} days before"
                )
            elif person.expected:
                latest = f"{esc(person.latest_topic)} on {esc(person.latest_date)}"
            else:
                latest = "no live talk expected by then"
            rows += (
                f"<tr><td>{esc(person.name)} ({esc(person.employee_id)})</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Worker</th><th>Attendance</th>"
            "<th>Attendance share</th><th>Latest live expected talk</th></tr>"
            + rows
            + "</table>"
        )

    def attendance_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._attendance_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._attendance_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "employee_id",
                "worker",
                "expected",
                "present",
                "absent",
                "withdrawn",
                "after_asof",
                "attendance_share",
                "sites",
                "latest_live_date",
                "latest_live_topic",
                "latest_live_present",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.employee_id,
                person.name,
                person.expected,
                person.present,
                person.absent,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                person.latest_date,
                person.latest_topic,
                "present"
                if person.latest_present and person.latest_date
                else "absent"
                if person.latest_date
                else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("attendance-board.csv", out.getvalue())
