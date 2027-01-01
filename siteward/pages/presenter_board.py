"""Presenter board: toolbox talks per presenter at a date.

A view over the existing toolbox talk register, not a second
register. The instruction duty behind the record is
1926.21(b)(2) (README, Toolbox talks); it prescribes no
frequency, duration, topic or presenter quota, so none is
assumed. The board is read at an as-of date the manager enters
and nothing is preselected. Per presenter it shows live talks
held by then, attendance present and expected across them with
the share in Decimal and undefined when nobody was expected,
the sites covered, and the latest live talk with its topic and
days before the date. Withdrawn talks and talks dated after
the entered date are counted apart and enter no live count; a
presenter with no live talk by then is named. Recording,
correcting, withdrawing, or restoring a talk on the toolbox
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


class _Presenter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.after = 0
        self.present = 0
        self.expected = 0
        self.sites: set[str] = set()
        self.latest_date = ""
        self.latest_topic = ""

    @property
    def share(self) -> str:
        return _share(self.present, self.expected)


class PresenterBoardMixin(BoardCommonMixin):
    def _presenter_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Presenter]:
        people: dict[str, _Presenter] = {}
        for row in conn.execute(
            "SELECT t.*, s.name AS site_name, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id) AS expected, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id AND a.present=1) AS present "
            "FROM toolbox_talks t JOIN sites s ON s.id=t.site_id "
            "ORDER BY t.talk_date, t.id"
        ):
            name = str(row["presenter"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Presenter(name)
                people[identity_key(name)] = person
            if asof is not None and str(row["talk_date"]) > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            person.present += int(row["present"])
            person.expected += int(row["expected"])
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_date = str(row["talk_date"])
            person.latest_topic = str(row["topic"])
        return list(people.values())

    def _presenter_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Presenter board",
            href="/presenter-board",
        )

    def presenter_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._presenter_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._presenter_board_rows(conn, asof)
        live = sum(p.live for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        present = sum(p.present for p in people)
        expected = sum(p.expected for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Presenter board</h1>"
            "<p>Toolbox talks per presenter, from the "
            "<a href='/toolbox'>toolbox register</a>: live talks "
            "held by the date you enter, attendance present and "
            "expected, sites covered, and the latest live talk. "
            "No talk frequency or presenter quota is built in; "
            "the as-of date is yours to enter. Record, correct, "
            "withdraw, or restore a talk on the toolbox screens "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(present, expected)
        summary = (
            f"<div class='card'><b>presenters: {len(people)}</b>"
            f" · live talks: {live}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · present: {present}"
            f" · expected: {expected}"
            f" · attendance share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who "
                "presented by then; no date is assumed.</p>"
                + summary
                + form
                + self._presenter_board_table(people, None)
            )
            return self.html("Presenter board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/presenter-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._presenter_board_table(people, asof)
        )
        return self.html("Presenter board", body)

    def _presenter_board_table(
        self, people: list[_Presenter], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {person.present} present · "
                f"{person.expected} expected · {len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_date and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_topic)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.live:
                latest = f"{esc(person.latest_topic)} on {esc(person.latest_date)}"
            else:
                latest = "no live talk by then"
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Presenter</th><th>Talks</th>"
            "<th>Attendance share</th><th>Latest live talk</th></tr>"
            + rows
            + "</table>"
        )

    def presenter_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._presenter_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._presenter_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "presenter",
                "live_talks",
                "withdrawn",
                "after_asof",
                "present",
                "expected",
                "attendance_share",
                "sites",
                "latest_live_date",
                "latest_live_topic",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name,
                person.live,
                person.withdrawn,
                person.after,
                person.present,
                person.expected,
                person.share,
                len(person.sites),
                person.latest_date,
                person.latest_topic,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("presenter-board.csv", out.getvalue())
