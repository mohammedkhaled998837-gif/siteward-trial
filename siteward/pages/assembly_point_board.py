"""Assembly point board: emergency drills per assembly point.

A view over the existing emergency drill register, not a second
register. 29 CFR 1926.35(b)(3) requires procedures to account
for all employees after emergency evacuation has been completed,
and 1926.35(e) covers training and reviewing the plan (README,
Emergency drills); that text names no assembly point and sets
no accounted share or evacuation-time target, so none is assumed
and the point is read as recorded. The board is read at an
as-of date the manager enters and nothing is preselected. Per
assembly point it shows live drills held by then, fully
accounted and with missing, expected, accounted and missing
headcounts with the accounted share in Decimal and undefined
when nothing was expected, sites, kinds, conductors and
scenarios covered, the latest live drill, and the fastest live
evacuation time as measured. Withdrawn drills and drills dated
after the entered date are counted apart and enter no live
count; a point with no live drill by then is named. Recording,
correcting, withdrawing, or restoring a drill on the drills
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


class _Point:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.after = 0
        self.fully = 0
        self.expected = 0
        self.accounted = 0
        self.sites: set[str] = set()
        self.kinds: set[str] = set()
        self.conductors: set[str] = set()
        self.scenarios: set[str] = set()
        self.latest_date = ""
        self.latest_id = ""
        self.fastest: int | None = None

    @property
    def with_missing(self) -> int:
        return self.live - self.fully

    @property
    def missing(self) -> int:
        return self.expected - self.accounted

    @property
    def share(self) -> str:
        return _share(self.accounted, self.expected)


class AssemblyPointBoardMixin(BoardCommonMixin):
    def _assembly_point_rows(self, conn: Connection, asof: date | None) -> list[_Point]:
        points: dict[str, _Point] = {}
        for row in conn.execute(
            "SELECT d.*, s.name AS site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id ORDER BY d.drill_date, d.id"
        ):
            name = str(row["assembly_point"])
            point = points.get(identity_key(name))
            if point is None:
                point = _Point(name)
                points[identity_key(name)] = point
            if asof is not None and str(row["drill_date"]) > asof.isoformat():
                point.after += 1
                continue
            if row["withdrawn"]:
                point.withdrawn += 1
                continue
            point.live += 1
            expected = int(row["expected_headcount"])
            accounted = int(row["accounted_headcount"])
            if accounted >= expected:
                point.fully += 1
            point.expected += expected
            point.accounted += accounted
            point.sites.add(identity_key(str(row["site_name"])))
            point.kinds.add(identity_key(str(row["kind"])))
            point.conductors.add(identity_key(str(row["conducted_by"])))
            point.scenarios.add(identity_key(str(row["scenario"])))
            point.latest_date = str(row["drill_date"])
            point.latest_id = str(row["drill_id"])
            seconds = int(row["evacuation_seconds"])
            if point.fastest is None or seconds < point.fastest:
                point.fastest = seconds
        return list(points.values())

    def _assembly_point_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Assembly point board",
            href="/assembly-point-board",
        )

    def assembly_point_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._assembly_point_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        points = self._assembly_point_rows(conn, asof)
        live = sum(p.live for p in points)
        withdrawn = sum(p.withdrawn for p in points)
        after = sum(p.after for p in points)
        fully = sum(p.fully for p in points)
        expected = sum(p.expected for p in points)
        accounted = sum(p.accounted for p in points)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Assembly point board</h1>"
            "<p>Emergency drills per assembly point as recorded, from "
            "the <a href='/drills'>drill register</a>: live drills "
            "held by the date you enter, fully accounted and with "
            "missing, expected, accounted and missing headcounts, "
            "sites, kinds, conductors and scenarios covered, the "
            "latest live drill, and the fastest live evacuation "
            "time as measured. No assembly-point quota, accounted-"
            "share target, or evacuation-time target is built in; "
            "the as-of date is yours to enter. Record, correct, "
            "withdraw, or restore a drill on the drills screens and "
            "the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(accounted, expected)
        summary = (
            f"<div class='card'><b>assembly points: {len(points)}</b>"
            f" · live drills: {live}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · fully accounted: {fully}"
            f" · with missing: {live - fully}"
            f" · expected: {expected}"
            f" · accounted: {accounted}"
            f" · missing: {expected - accounted}"
            f" · accounted share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which assembly "
                "points were used by then; no date is assumed.</p>"
                + summary
                + form
                + self._assembly_point_table(points, None)
            )
            return self.html("Assembly point board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/assembly-point-board.csv?asof="
            + quote(asof.isoformat())
            + "'>Download board CSV</a></p>"
            + self._assembly_point_table(points, asof)
        )
        return self.html("Assembly point board", body)

    def _assembly_point_table(self, points: list[_Point], asof: date | None) -> str:
        rows = ""
        for point in points:
            counts = (
                f"{point.live} live · {point.withdrawn} withdrawn · "
                f"{point.after} after as-of · {point.fully} fully "
                f"accounted · {point.with_missing} with missing · "
                f"{point.expected} expected · {point.accounted} "
                f"accounted · {point.missing} missing · "
                f"{len(point.sites)} sites · {len(point.kinds)} kinds · "
                f"{len(point.conductors)} conductors · "
                f"{len(point.scenarios)} scenarios"
            )
            share = "undefined" if asof is None else point.share
            if point.latest_date and asof is not None:
                days = (asof - date.fromisoformat(point.latest_date)).days
                latest = (
                    f"{esc(point.latest_id)} on {esc(point.latest_date)}, "
                    f"{days} days before · fastest live {point.fastest}s"
                )
            elif point.live:
                latest = (
                    f"{esc(point.latest_id)} on {esc(point.latest_date)}"
                    f" · fastest live {point.fastest}s"
                )
            else:
                latest = "no live drill by then"
            rows += (
                f"<tr><td>{esc(point.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Assembly point</th><th>Drills</th>"
            "<th>Accounted share</th><th>Latest live drill</th></tr>"
            + rows
            + "</table>"
        )

    def assembly_point_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._assembly_point_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        points = self._assembly_point_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "assembly_point",
                "live_drills",
                "withdrawn",
                "after_asof",
                "fully_accounted",
                "with_missing",
                "expected",
                "accounted",
                "missing",
                "accounted_share",
                "sites",
                "kinds",
                "conductors",
                "scenarios",
                "latest_live_date",
                "latest_live_drill",
                "fastest_live_seconds",
            ]
        )
        for point in points:
            values: list[object] = [
                asof.isoformat(),
                point.name,
                point.live,
                point.withdrawn,
                point.after,
                point.fully,
                point.with_missing,
                point.expected,
                point.accounted,
                point.missing,
                point.share,
                len(point.sites),
                len(point.kinds),
                len(point.conductors),
                len(point.scenarios),
                point.latest_date,
                point.latest_id,
                "" if point.fastest is None else point.fastest,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("assembly-point-board.csv", out.getvalue())
