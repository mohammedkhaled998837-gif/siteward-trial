"""Conductor board: emergency drills per conductor at a date.

A view over the existing emergency drills register, not a
second register. 29 CFR 1926.35(b)(3) requires procedures to
account for all employees after emergency evacuation has been
completed, and 1926.35(e) covers training and reviewing the
plan (README, Emergency drills); that text sets no drill
frequency, no evacuation-time target and no conductor quota,
so none is assumed. The board is read at an as-of date the
manager enters and nothing is preselected. Per conductor as
recorded it shows live drills held by then, the expected and
accounted headcounts summed over them, the accounted share in
Decimal and undefined when nothing was expected, the sites
covered, the findings on those drills and how many converted
to corrective actions, and the latest live drill named with
how many days before the date it was held. Findings carry no
date of their own, so they count with their drill as now
recorded, named as such. Withdrawn drills and drills dated
after the entered date are counted apart and enter no live
count; a conductor with no live drill by then is named.
Recording, correcting, withdrawing, or restoring a drill, or
adding or converting a finding, on the drills screens moves
the board.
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


class _Conductor:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.after = 0
        self.expected = 0
        self.accounted = 0
        self.findings = 0
        self.converted = 0
        self.sites: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _share(self.accounted, self.expected)


class ConductorBoardMixin(BoardCommonMixin):
    def _conductor_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Conductor]:
        people: dict[str, _Conductor] = {}
        findings: dict[int, tuple[int, int]] = {}
        for row in conn.execute(
            "SELECT drill_id, COUNT(*) AS n, "
            "SUM(CASE WHEN action_id IS NOT NULL THEN 1 ELSE 0 END) "
            "AS converted FROM drill_findings GROUP BY drill_id"
        ):
            findings[int(row["drill_id"])] = (
                int(row["n"]),
                int(row["converted"] or 0),
            )
        for row in conn.execute(
            "SELECT d.*, s.name AS site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id "
            "ORDER BY d.drill_date, d.id"
        ):
            name = str(row["conducted_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Conductor(name)
                people[identity_key(name)] = person
            if asof is not None and str(row["drill_date"]) > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            person.expected += int(row["expected_headcount"])
            person.accounted += int(row["accounted_headcount"])
            person.sites.add(identity_key(str(row["site_name"])))
            found, converted = findings.get(int(row["id"]), (0, 0))
            person.findings += found
            person.converted += converted
            person.latest_id = str(row["drill_id"])
            person.latest_date = str(row["drill_date"])
        return list(people.values())

    def _conductor_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Conductor board",
            href="/conductor-board",
        )

    def conductor_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._conductor_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._conductor_board_rows(conn, asof)
        live = sum(p.live for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        expected = sum(p.expected for p in people)
        accounted = sum(p.accounted for p in people)
        found = sum(p.findings for p in people)
        converted = sum(p.converted for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Conductor board</h1>"
            "<p>Emergency drills per conductor as recorded, from "
            "the <a href='/drills'>drills register</a>: live "
            "drills held by the date you enter, expected and "
            "accounted headcounts, sites covered, findings and "
            "conversions, and the latest live drill. Findings "
            "count with their drill as now recorded. No drill "
            "frequency, evacuation-time target or conductor "
            "quota is built in; the as-of date is yours to "
            "enter. Record, correct, withdraw, or restore a "
            "drill on the drills screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(accounted, expected)
        summary = (
            f"<div class='card'><b>conductors: {len(people)}</b>"
            f" · live drills: {live}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · expected: {expected}"
            f" · accounted: {accounted}"
            f" · accounted share: {share}"
            f" · findings: {found}"
            f" · converted: {converted}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who "
                "conducted drills by then; no date is assumed.</p>"
                + summary
                + form
                + self._conductor_board_table(people, None)
            )
            return self.html("Conductor board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/conductor-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._conductor_board_table(people, asof)
        )
        return self.html("Conductor board", body)

    def _conductor_board_table(
        self, people: list[_Conductor], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {person.expected} expected · "
                f"{person.accounted} accounted · {len(person.sites)} sites · "
                f"{person.findings} findings · {person.converted} converted"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_id:
                latest = f"{esc(person.latest_id)} on {esc(person.latest_date)}"
            else:
                latest = "no live drill by then"
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Conductor</th><th>Drills</th>"
            "<th>Accounted share</th><th>Latest live drill</th></tr>"
            + rows
            + "</table>"
        )

    def conductor_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._conductor_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._conductor_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "conductor",
                "live_drills",
                "withdrawn",
                "after_asof",
                "expected",
                "accounted",
                "accounted_share",
                "sites",
                "findings",
                "converted",
                "latest_live_drill",
                "latest_live_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name,
                person.live,
                person.withdrawn,
                person.after,
                person.expected,
                person.accounted,
                person.share,
                len(person.sites),
                person.findings,
                person.converted,
                person.latest_id,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("conductor-board.csv", out.getvalue())
