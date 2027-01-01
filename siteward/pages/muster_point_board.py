"""Muster point board: named muster per muster point at a date.

A view over the existing emergency drills and their named
muster, not a second register. 29 CFR 1926.35(b)(3) requires
procedures to account for all employees after emergency
evacuation has been completed, and 1926.35(e) covers training
and reviewing the plan (README, Emergency drills,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35);
that text names no muster point and sets no accounted share to
reach, so the point is read as recorded, no target is assumed,
and the board is read at a date the manager enters with nothing
preselected. Per muster point it counts the named entries on
live drills held by then, accounted and missing, the accounted
share in Decimal and undefined when there is no live named
entry, the drills and sites covered, and the latest live drill
named with how many days before the entered date it was held.
Withdrawn entries, entries on withdrawn drills, and entries on
drills held after the entered date are counted apart and enter
no live count; a point with no live named entry by then is
named. Recording, correcting, withdrawing, or restoring a
drill or a muster entry on the drills screen moves the board.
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
        self.named = 0
        self.accounted = 0
        self.withdrawn_entries = 0
        self.on_withdrawn_drills = 0
        self.after = 0
        self.drills: set[int] = set()
        self.sites: set[str] = set()
        self.latest_drill_id = ""
        self.latest_drill_date = ""

    @property
    def missing(self) -> int:
        return self.named - self.accounted

    @property
    def share(self) -> str:
        return _share(self.accounted, self.named)


class MusterPointBoardMixin(BoardCommonMixin):
    def _muster_point_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Point]:
        points: dict[str, _Point] = {}
        for row in conn.execute(
            "SELECT m.*, d.drill_id AS drill_code, d.drill_date, "
            "d.withdrawn AS drill_withdrawn, s.name AS site_name "
            "FROM drill_muster m "
            "JOIN emergency_drills d ON d.id=m.drill_id "
            "JOIN sites s ON s.id=d.site_id "
            "ORDER BY d.drill_date, d.id, m.id"
        ):
            name = str(row["muster_point"])
            key = identity_key(name)
            point = points.get(key)
            if point is None:
                point = _Point(name)
                points[key] = point
            if asof is not None and str(row["drill_date"]) > asof.isoformat():
                point.after += 1
                continue
            if row["drill_withdrawn"]:
                point.on_withdrawn_drills += 1
                continue
            if row["withdrawn"]:
                point.withdrawn_entries += 1
                continue
            point.named += 1
            if str(row["status"]) == "accounted":
                point.accounted += 1
            point.drills.add(int(row["drill_id"]))
            point.sites.add(identity_key(str(row["site_name"])))
            point.latest_drill_id = str(row["drill_code"])
            point.latest_drill_date = str(row["drill_date"])
        return list(points.values())

    def _muster_point_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Muster point board",
            href="/muster-point-board",
        )

    def muster_point_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._muster_point_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        points = self._muster_point_board_rows(conn, asof)
        named = sum(p.named for p in points)
        accounted = sum(p.accounted for p in points)
        withdrawn = sum(p.withdrawn_entries for p in points)
        on_withdrawn = sum(p.on_withdrawn_drills for p in points)
        after = sum(p.after for p in points)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Muster point board</h1>"
            "<p>Named muster per muster point as recorded, from "
            "the <a href='/drills'>emergency drills</a>: named, "
            "accounted and missing on live drills held by the "
            "date you enter, the drills and sites covered, and "
            "the latest live drill. No muster point and no "
            "accounted share to reach is built in; the as-of "
            "date is yours to enter. Record, correct, withdraw, "
            "or restore a drill or a muster entry on the drills "
            "screen and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(accounted, named)
        summary = (
            f"<div class='card'><b>points: {len(points)}</b>"
            f" · named: {named}"
            f" · accounted: {accounted}"
            f" · missing: {named - accounted}"
            f" · withdrawn entries: {withdrawn}"
            f" · on withdrawn drills: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · accounted share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the muster by "
                "point by then; no date is assumed.</p>"
                + summary
                + form
                + self._muster_point_board_table(points, None)
            )
            return self.html("Muster point board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/muster-point-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._muster_point_board_table(points, asof)
        )
        return self.html("Muster point board", body)

    def _muster_point_board_table(self, points: list[_Point], asof: date | None) -> str:
        rows = ""
        for point in points:
            counts = (
                f"{point.named} named · {point.accounted} accounted · "
                f"{point.missing} missing · "
                f"{point.withdrawn_entries} withdrawn entries · "
                f"{point.on_withdrawn_drills} on withdrawn drills · "
                f"{point.after} after as-of · {len(point.drills)} drills · "
                f"{len(point.sites)} sites"
            )
            share = "undefined" if asof is None else point.share
            if point.latest_drill_id and asof is not None:
                days = (asof - date.fromisoformat(point.latest_drill_date)).days
                latest = (
                    f"{esc(point.latest_drill_id)} on "
                    f"{esc(point.latest_drill_date)}, {days} days before"
                )
            elif point.latest_drill_id:
                latest = (
                    f"{esc(point.latest_drill_id)} on {esc(point.latest_drill_date)}"
                )
            else:
                latest = "no live named entry by then"
            rows += (
                f"<tr><td>{esc(point.name) if point.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Muster point</th><th>Named muster</th>"
            "<th>Accounted share</th><th>Latest live drill</th></tr>"
            + rows
            + "</table>"
        )

    def muster_point_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._muster_point_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        points = self._muster_point_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "muster_point",
                "named",
                "accounted",
                "missing",
                "withdrawn_entries",
                "on_withdrawn_drills",
                "after_asof",
                "accounted_share",
                "drills",
                "sites",
                "latest_drill",
                "latest_drill_date",
            ]
        )
        for point in points:
            values: list[object] = [
                asof.isoformat(),
                point.name if point.name else "not recorded",
                point.named,
                point.accounted,
                point.missing,
                point.withdrawn_entries,
                point.on_withdrawn_drills,
                point.after,
                point.share,
                len(point.drills),
                len(point.sites),
                point.latest_drill_id,
                point.latest_drill_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("muster-point-board.csv", out.getvalue())
