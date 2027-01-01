"""Walker board: safety walks per walker at a date.

A view over the management safety walks register, not a
second register. 29 CFR 1926.20(b)(2) requires programs to
provide for frequent and regular inspections of the job
sites, materials, and equipment to be made by competent
persons designated by the employers (README, Management
safety walks); that text sets no walk frequency, no
severity scale, no closing deadline, and no walker quota,
so none is assumed here. The board is read at an as-of date
the manager enters and nothing is preselected. Per walker
as recorded it shows live (standing) walks by then, their
live findings open / closed / overdue past the due date set
on the walk, the closed share in Decimal and undefined when
there is no live finding, sites and areas touched, the
latest live walk named, and the oldest open finding named
with its due date. Withdrawn walks, withdrawn findings on
standing walks, and walks after the entered date are counted
apart and enter no live count; a walker with no live walk by
then is named. Recording, closing, reopening, correcting,
withdrawing, or restoring a walk or finding on the safety
walks screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell


class _Walker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live_walks = 0
        self.withdrawn = 0
        self.after = 0
        self.withdrawn_findings = 0
        self.findings: list[Row] = []
        self.sites: set[str] = set()
        self.areas: set[str] = set()
        self.latest_walk = ""
        self.latest_area = ""
        self.latest_date = ""

    @property
    def open_findings(self) -> list[Row]:
        return [f for f in self.findings if not f["closed_date"]]

    @property
    def closed(self) -> int:
        return len(self.findings) - len(self.open_findings)

    def overdue(self, asof: date) -> int:
        return sum(
            1
            for f in self.open_findings
            if date.fromisoformat(str(f["due_date"])) < asof
        )

    @property
    def share(self) -> str:
        return _share(self.closed, len(self.findings))


class WalkerBoardMixin(BoardCommonMixin):
    def _walker_board_rows(self, conn: Connection, asof: date | None) -> list[_Walker]:
        people: dict[str, _Walker] = {}
        live_walkers: dict[int, _Walker] = {}
        for row in conn.execute(
            "SELECT w.*, s.name AS site_name FROM safety_walks w "
            "JOIN sites s ON s.id=w.site_id "
            "ORDER BY w.walk_date, w.id"
        ):
            name = str(row["walked_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Walker(name)
                people[identity_key(name)] = person
            walked = str(row["walk_date"])[:10]
            if asof is not None and walked > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live_walks += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.areas.add(identity_key(str(row["area"])))
            person.latest_walk = str(row["walk_id"])
            person.latest_area = str(row["area"])
            person.latest_date = walked
            live_walkers[int(row["id"])] = person
        for finding in conn.execute(
            "SELECT * FROM safety_findings ORDER BY due_date, id"
        ):
            person = live_walkers.get(int(finding["walk_id"]))
            if person is None:
                continue
            if finding["withdrawn"]:
                person.withdrawn_findings += 1
                continue
            person.findings.append(finding)
        return list(people.values())

    def _walker_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Walker board",
            href="/walker-board",
        )

    def walker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._walker_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._walker_board_rows(conn, asof)
        live_walks = sum(p.live_walks for p in people)
        findings = sum(len(p.findings) for p in people)
        open_count = sum(len(p.open_findings) for p in people)
        closed = findings - open_count
        overdue = sum(p.overdue(asof) for p in people) if asof is not None else 0
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Walker board</h1>"
            "<p>Management safety walks per walker as "
            "recorded, from the <a href='/safety-walk'>safety "
            "walks register</a>: live walks by the date you "
            "enter, their findings open, closed, and overdue "
            "past the due date set on the walk, sites and "
            "areas touched, the latest live walk, and the "
            "oldest open finding. No walk frequency or walker "
            "quota is built in; the as-of date is yours to "
            "enter. Record, close, reopen, withdraw, or "
            "restore a walk or finding on the safety walks "
            "screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, findings)
        summary = (
            f"<div class='card'><b>walkers: {len(people)}</b>"
            f" · live walks: {live_walks}"
            f" · findings: {findings}"
            f" · open: {open_count}"
            f" · closed: {closed}"
            f" · overdue: {overdue}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · closed share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "walked by then; no date is assumed.</p>"
                + summary
                + form
                + self._walker_board_table(people, None)
            )
            return self.html("Walker board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/walker-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._walker_board_table(people, asof)
        )
        return self.html("Walker board", body)

    def _walker_board_table(self, people: list[_Walker], asof: date | None) -> str:
        rows = ""
        for person in people:
            overdue = person.overdue(asof) if asof is not None else 0
            counts = (
                f"{person.live_walks} live walks · "
                f"{len(person.findings)} findings · "
                f"{len(person.open_findings)} open · "
                f"{person.closed} closed · {overdue} overdue · "
                f"{person.withdrawn} withdrawn · "
                f"{person.withdrawn_findings} withdrawn findings · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · {len(person.areas)} areas"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_walk and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_walk)} {esc(person.latest_area)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_walk:
                latest = (
                    f"{esc(person.latest_walk)} {esc(person.latest_area)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live walk by then"
            if person.open_findings:
                oldest = person.open_findings[0]
                latest += (
                    f"; oldest open {esc(str(oldest['finding_id']))} "
                    f"due {esc(str(oldest['due_date']))}"
                )
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Walker</th><th>Walks and findings</th>"
            "<th>Closed share</th><th>Latest live walk</th></tr>" + rows + "</table>"
        )

    def walker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._walker_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._walker_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "walker",
                "live_walks",
                "findings",
                "open",
                "closed",
                "overdue",
                "withdrawn_walks",
                "withdrawn_findings",
                "after_asof",
                "closed_share",
                "sites",
                "areas",
                "latest_walk",
                "latest_area",
                "latest_date",
                "oldest_open_finding",
                "oldest_open_due",
            ]
        )
        for person in people:
            oldest = person.open_findings[0] if person.open_findings else None
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live_walks,
                len(person.findings),
                len(person.open_findings),
                person.closed,
                person.overdue(asof),
                person.withdrawn,
                person.withdrawn_findings,
                person.after,
                person.share,
                len(person.sites),
                len(person.areas),
                person.latest_walk,
                person.latest_area,
                person.latest_date,
                str(oldest["finding_id"]) if oldest is not None else "",
                str(oldest["due_date"]) if oldest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("walker-board.csv", out.getvalue())
