"""Finding closer board: walk findings per closer as recorded.

A view over the safety-walk register, not a second register.
29 CFR 1926.20(b)(2) requires frequent and regular inspections
of job sites, materials, and equipment by competent persons
(https://www.ecfr.gov/current/title-29/section-1926.20); that
text sets no closing deadline, so each finding's entered due
date decides on time or late, no closer quota or on-time
target is assumed and the board is read at a date the manager
enters, nothing preselected. Per closer as recorded it shows
live closures by then split on time and late, the on-time
share in Decimal and undefined when there is no live closure,
sites, owners and priorities covered, total late days, and
the latest live closure named. A withdrawn finding or walk
and a closure dated after the entered date count apart in
that precedence and enter no live count; a closer with no
live closure by then is named. A closer typed respelled
(case or spacing) is the same closer and counts once under
the first recorded spelling. Closing or reopening a finding
on the safety-walk screens moves the board.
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


class _Closer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.on_time = 0
        self.withdrawn = 0
        self.after = 0
        self.late_days = 0
        self.sites: set[str] = set()
        self.owners: set[str] = set()
        self.priorities: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""
        self.latest_due = ""

    @property
    def late(self) -> int:
        return self.live - self.on_time

    @property
    def share(self) -> str:
        return _share(self.on_time, self.live)


class FindingCloserBoardMixin(BoardCommonMixin):
    def _finding_closer_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Closer]:
        people: dict[str, _Closer] = {}
        for row in conn.execute(
            "SELECT f.finding_id, f.due_date, f.closed_date, "
            "f.closed_by, f.owner, f.priority, f.withdrawn AS f_wd, "
            "w.withdrawn AS w_wd, s.name AS site_name "
            "FROM safety_findings f "
            "JOIN safety_walks w ON w.id = f.walk_id "
            "JOIN sites s ON s.id = w.site_id "
            "WHERE f.closed_by != '' AND f.closed_date != '' "
            "ORDER BY f.closed_date, f.id"
        ):
            name = str(row["closed_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Closer(name)
                people[identity_key(name)] = person
            if row["f_wd"] or row["w_wd"]:
                person.withdrawn += 1
                continue
            done = str(row["closed_date"])[:10]
            if asof is not None and done > asof.isoformat():
                person.after += 1
                continue
            person.live += 1
            due = str(row["due_date"])[:10]
            if done <= due:
                person.on_time += 1
            else:
                person.late_days += (
                    date.fromisoformat(done) - date.fromisoformat(due)
                ).days
            person.sites.add(identity_key(str(row["site_name"])))
            person.owners.add(identity_key(str(row["owner"])))
            person.priorities.add(identity_key(str(row["priority"])))
            person.latest_id = str(row["finding_id"])
            person.latest_date = done
            person.latest_due = due
        return list(people.values())

    def _finding_closer_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Finding closer board",
            href="/finding-closer-board",
        )

    def finding_closer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._finding_closer_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._finding_closer_rows(conn, asof)
        live = sum(p.live for p in people)
        on_time = sum(p.on_time for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Finding closer board</h1>"
            "<p>Safety-walk finding closures per closer as "
            "recorded, from the <a href='/safety-walk'>safety "
            "walks</a>: live closures by the date you enter, "
            "split on time and late against each finding's "
            "entered due date, sites, owners and priorities "
            "covered, and the latest live closure. No closing "
            "deadline, closer quota or on-time target is built "
            "in and the as-of date is yours to enter. Close or "
            "reopen a finding on the safety-walk screens and "
            "the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(on_time, live)
        summary = (
            f"<div class='card'><b>closers: {len(people)}</b>"
            f" · live closures: {live}"
            f" · on time: {on_time}"
            f" · late: {live - on_time}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · on-time share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "closed by then; no date is assumed.</p>"
                + summary
                + form
                + self._finding_closer_table(people, None)
            )
            return self.html("Finding closer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/finding-closer-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._finding_closer_table(people, asof)
        )
        return self.html("Finding closer board", body)

    def _finding_closer_table(self, people: list[_Closer], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.on_time} on time · "
                f"{person.late} late · {person.late_days} late days · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites · "
                f"{len(person.owners)} owners · "
                f"{len(person.priorities)} priorities"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} closed "
                    f"{esc(person.latest_date)} due {esc(person.latest_due)}, "
                    f"{days} days before"
                )
            elif person.latest_id:
                latest = (
                    f"{esc(person.latest_id)} closed "
                    f"{esc(person.latest_date)} due {esc(person.latest_due)}"
                )
            else:
                latest = "no live closure by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Closer</th><th>Closures</th>"
            "<th>On-time share</th><th>Latest live closure</th></tr>"
            + rows
            + "</table>"
        )

    def finding_closer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._finding_closer_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._finding_closer_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "closer",
                "live_closures",
                "on_time",
                "late",
                "late_days",
                "withdrawn",
                "after_asof",
                "on_time_share",
                "sites",
                "owners",
                "priorities",
                "latest_finding",
                "latest_date",
                "latest_due",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.on_time,
                person.late,
                person.late_days,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.owners),
                len(person.priorities),
                person.latest_id,
                person.latest_date,
                person.latest_due,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("finding-closer-board.csv", out.getvalue())
