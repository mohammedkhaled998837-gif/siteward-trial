"""Counter board: named muster per counter at a date.

A view over the existing emergency drills and their named
muster, not a second register. 29 CFR 1926.35(b)(3) requires
procedures to account for all employees after emergency
evacuation has been completed, and 1926.35(e) covers training
and reviewing the plan (README, Emergency drills,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35);
that text names no counter and sets no accounted share to
reach, so the counter is read as recorded, no target is
assumed, and the board is read at a date the manager enters
with nothing preselected. Per counter it counts the named
entries on live drills held by then, accounted and missing
with the missing people named, the accounted share in Decimal
and undefined when there is no live named entry, the drills,
sites and muster points covered, and the latest live drill
named with how many days before the entered date it was held.
Withdrawn entries, entries on withdrawn drills, and entries on
drills held after the entered date are counted apart and enter
no live count; a counter with no live named entry by then is
named, and a blank counter is not recorded, never merged into
a person. Recording, correcting, withdrawing, or restoring a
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


class _Counter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.named = 0
        self.accounted = 0
        self.withdrawn_entries = 0
        self.on_withdrawn_drills = 0
        self.after = 0
        self.drills: set[int] = set()
        self.sites: set[str] = set()
        self.points: set[str] = set()
        self.missing_names: list[str] = []
        self.latest_drill_id = ""
        self.latest_drill_date = ""

    @property
    def missing(self) -> int:
        return self.named - self.accounted

    @property
    def share(self) -> str:
        return _share(self.accounted, self.named)


class CounterBoardMixin(BoardCommonMixin):
    def _counter_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Counter]:
        counters: dict[str, _Counter] = {}
        for row in conn.execute(
            "SELECT m.*, d.drill_id AS drill_code, d.drill_date, "
            "d.withdrawn AS drill_withdrawn, s.name AS site_name "
            "FROM drill_muster m "
            "JOIN emergency_drills d ON d.id=m.drill_id "
            "JOIN sites s ON s.id=d.site_id "
            "ORDER BY d.drill_date, d.id, m.id"
        ):
            name = str(row["counted_by"])
            counter = counters.get(identity_key(name))
            if counter is None:
                counter = _Counter(name)
                counters[identity_key(name)] = counter
            if asof is not None and str(row["drill_date"]) > asof.isoformat():
                counter.after += 1
                continue
            if row["drill_withdrawn"]:
                counter.on_withdrawn_drills += 1
                continue
            if row["withdrawn"]:
                counter.withdrawn_entries += 1
                continue
            counter.named += 1
            if str(row["status"]) == "accounted":
                counter.accounted += 1
            else:
                counter.missing_names.append(str(row["person_name"]))
            counter.drills.add(int(row["drill_id"]))
            counter.sites.add(identity_key(str(row["site_name"])))
            counter.points.add(identity_key(str(row["muster_point"])))
            counter.latest_drill_id = str(row["drill_code"])
            counter.latest_drill_date = str(row["drill_date"])
        return list(counters.values())

    def _counter_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Counter board",
            href="/counter-board",
        )

    def counter_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._counter_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        counters = self._counter_board_rows(conn, asof)
        named = sum(c.named for c in counters)
        accounted = sum(c.accounted for c in counters)
        withdrawn = sum(c.withdrawn_entries for c in counters)
        on_withdrawn = sum(c.on_withdrawn_drills for c in counters)
        after = sum(c.after for c in counters)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Counter board</h1>"
            "<p>Named muster per counter as recorded, from "
            "the <a href='/drills'>emergency drills</a>: named, "
            "accounted and missing on live drills held by the "
            "date you enter, the missing people named, the "
            "drills, sites and muster points covered, and the "
            "latest live drill. No counter and no accounted "
            "share to reach is built in; the as-of date is "
            "yours to enter. Record, correct, withdraw, or "
            "restore a drill or a muster entry on the drills "
            "screen and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(accounted, named)
        summary = (
            f"<div class='card'><b>counters: {len(counters)}</b>"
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
                "counter by then; no date is assumed.</p>"
                + summary
                + form
                + self._counter_board_table(counters, None)
            )
            return self.html("Counter board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/counter-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._counter_board_table(counters, asof)
        )
        return self.html("Counter board", body)

    def _counter_board_table(self, counters: list[_Counter], asof: date | None) -> str:
        rows = ""
        for counter in counters:
            counts = (
                f"{counter.named} named · {counter.accounted} accounted · "
                f"{counter.missing} missing · "
                f"{counter.withdrawn_entries} withdrawn entries · "
                f"{counter.on_withdrawn_drills} on withdrawn drills · "
                f"{counter.after} after as-of · {len(counter.drills)} drills · "
                f"{len(counter.sites)} sites · "
                f"{len(counter.points)} muster points"
            )
            if counter.missing_names:
                counts += " · missing named: " + ", ".join(
                    esc(name) for name in counter.missing_names
                )
            share = "undefined" if asof is None else counter.share
            if counter.latest_drill_id and asof is not None:
                days = (asof - date.fromisoformat(counter.latest_drill_date)).days
                latest = (
                    f"{esc(counter.latest_drill_id)} on "
                    f"{esc(counter.latest_drill_date)}, {days} days before"
                )
            elif counter.latest_drill_id:
                latest = (
                    f"{esc(counter.latest_drill_id)} on "
                    f"{esc(counter.latest_drill_date)}"
                )
            else:
                latest = "no live named entry by then"
            rows += (
                f"<tr><td>{esc(counter.name) if counter.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Counter</th><th>Named muster</th>"
            "<th>Accounted share</th><th>Latest live drill</th></tr>"
            + rows
            + "</table>"
        )

    def counter_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._counter_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        counters = self._counter_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "counter",
                "named",
                "accounted",
                "missing",
                "withdrawn_entries",
                "on_withdrawn_drills",
                "after_asof",
                "accounted_share",
                "drills",
                "sites",
                "muster_points",
                "missing_named",
                "latest_drill",
                "latest_drill_date",
            ]
        )
        for counter in counters:
            values: list[object] = [
                asof.isoformat(),
                counter.name if counter.name else "not recorded",
                counter.named,
                counter.accounted,
                counter.missing,
                counter.withdrawn_entries,
                counter.on_withdrawn_drills,
                counter.after,
                counter.share,
                len(counter.drills),
                len(counter.sites),
                len(counter.points),
                "; ".join(counter.missing_names),
                counter.latest_drill_id,
                counter.latest_drill_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("counter-board.csv", out.getvalue())
