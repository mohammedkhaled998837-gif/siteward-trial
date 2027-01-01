"""Scenario board: emergency drills per scenario as recorded.

A view over the emergency drills register, not a second
register. 29 CFR 1926.35(b)(3) requires procedures to account
for all employees after emergency evacuation and 1926.35(e)
covers training and reviewing the plan (README, Emergency
drills); that text sets no drill frequency and no
evacuation-time target, so the board assumes no scenario
quota or accounted-share target and reads the scenario,
kind, conductor, and headcounts exactly as entered. It is
read at a date the manager enters; nothing is assumed or
preselected. Per scenario as recorded it counts live drills
by then split fully accounted and with missing (accounted
below expected), expected and accounted headcounts, the
accounted share in Decimal and undefined when there is no
live drill or no expected headcount, sites, kinds, and
conductors touched, and the latest live drill. Withdrawn
drills and drills dated after the entered date are counted
apart in that precedence and enter no live count; a scenario
with no live drill by then is named. Recording, correcting,
withdrawing, or restoring a drill on the drills screen moves
the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _scenario_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Scenario:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.fully = 0
        self.missing = 0
        self.expected = 0
        self.accounted = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[int] = set()
        self.kinds: set[str] = set()
        self.conductors: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _scenario_share(self.accounted, self.expected)


class ScenarioBoardMixin(BoardCommonMixin):
    def _scenario_rows(self, conn: Connection, asof: date | None) -> list[_Scenario]:
        scenarios: dict[str, _Scenario] = {}
        rows = conn.execute("SELECT * FROM emergency_drills ORDER BY drill_date, id")
        for row in rows:
            name = str(row["scenario"] or "")
            key = identity_key(name)
            scenario = scenarios.get(key)
            if scenario is None:
                scenario = _Scenario(name)
                scenarios[key] = scenario
            if asof is not None and row["drill_date"] > asof.isoformat():
                scenario.after += 1
                continue
            if row["withdrawn"]:
                scenario.withdrawn += 1
                continue
            scenario.live += 1
            expected = int(row["expected_headcount"])
            accounted = int(row["accounted_headcount"])
            if accounted >= expected:
                scenario.fully += 1
            else:
                scenario.missing += 1
            scenario.expected += expected
            scenario.accounted += accounted
            scenario.sites.add(int(row["site_id"]))
            scenario.kinds.add(identity_key(str(row["kind"] or "")))
            scenario.conductors.add(identity_key(str(row["conducted_by"] or "")))
            scenario.latest_id = str(row["drill_id"] or "")
            scenario.latest_date = str(row["drill_date"])
        return list(scenarios.values())

    def scenario_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entered_board_asof(
            q,
            csv_export=False,
            title="Scenario board",
            href="/scenario-board",
        )
        if bad is not None:
            return bad
        scenarios = self._scenario_rows(conn, asof)
        live = sum(x.live for x in scenarios)
        withdrawn = sum(x.withdrawn for x in scenarios)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Scenario board</h1>"
            "<p>Emergency drills per scenario as recorded, from "
            "the <a href='/drills'>emergency drills register</a>: "
            "live drills by the date you enter, split fully "
            "accounted and with missing, expected and accounted "
            "headcounts, sites, kinds, and conductors touched, "
            "and the latest live drill. Accounting for all "
            "employees after evacuation is 1926.35(b)(3); no "
            "scenario quota or accounted-share target is built "
            "in, and the as-of date is yours to enter. Record, "
            "correct, withdraw, or restore a drill on the "
            "drills screen and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the drills "
                "then; no date is assumed.</p>"
                f"<div class='card'><b>scenarios: {len(scenarios)}</b>"
                f" · live drills: {live}"
                " · accounted share: undefined"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._scenario_table(scenarios, None)
            )
            return self.html("Scenario board", body)
        expected = sum(x.expected for x in scenarios)
        accounted = sum(x.accounted for x in scenarios)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>scenarios: {len(scenarios)}</b>"
            f" · live drills: {live}"
            f" · fully accounted: {sum(x.fully for x in scenarios)}"
            f" · with missing: {sum(x.missing for x in scenarios)}"
            f" · expected: {expected}"
            f" · accounted: {accounted}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {sum(x.after for x in scenarios)}"
            f" · accounted share: {_scenario_share(accounted, expected)}"
            "</div>" + form + f"<p><a href='/scenario-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._scenario_table(scenarios, asof)
        )
        return self.html("Scenario board", body)

    def _scenario_table(self, scenarios: list[_Scenario], asof: date | None) -> str:
        rows = ""
        for scenario in scenarios:
            counts = (
                f"{scenario.live} live drills · "
                f"{scenario.fully} fully accounted · "
                f"{scenario.missing} with missing · "
                f"{scenario.expected} expected · "
                f"{scenario.accounted} accounted · "
                f"{scenario.withdrawn} withdrawn · "
                f"{scenario.after} after as-of · "
                f"{len(scenario.sites)} sites · "
                f"{len(scenario.kinds)} kinds · "
                f"{len(scenario.conductors)} conductors"
            )
            share = "undefined" if asof is None else scenario.share
            if scenario.latest_id and asof is not None:
                days = (asof - date.fromisoformat(scenario.latest_date)).days
                latest = (
                    f"{esc(scenario.latest_id)} "
                    f"{esc(scenario.latest_date)}, {days} days before"
                )
            elif scenario.latest_id:
                latest = f"{esc(scenario.latest_id)} {esc(scenario.latest_date)}"
            else:
                latest = "no live drill by then"
            rows += (
                f"<tr><td>{esc(scenario.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Scenario</th><th>Drills</th>"
            "<th>Accounted share</th><th>Latest live drill</th></tr>"
            + rows
            + "</table>"
        )

    def scenario_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entered_board_asof(
            q,
            csv_export=True,
            title="Scenario board",
            href="/scenario-board",
        )
        if bad is not None:
            return bad
        assert asof is not None
        scenarios = self._scenario_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "scenario",
                "live_drills",
                "fully_accounted",
                "with_missing",
                "expected",
                "accounted",
                "withdrawn",
                "after_asof",
                "accounted_share",
                "sites",
                "kinds",
                "conductors",
                "latest_drill",
                "latest_drill_date",
            ]
        )
        for scenario in scenarios:
            values: list[object] = [
                asof.isoformat(),
                scenario.name,
                scenario.live,
                scenario.fully,
                scenario.missing,
                scenario.expected,
                scenario.accounted,
                scenario.withdrawn,
                scenario.after,
                scenario.share,
                len(scenario.sites),
                len(scenario.kinds),
                len(scenario.conductors),
                scenario.latest_id,
                scenario.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("scenario-board.csv", out.getvalue())
